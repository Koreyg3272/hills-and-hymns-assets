#!/usr/bin/env python3
"""Hills & Hymns garment swap. Run from the publisher folder (needs publish.py).
  python3 swap.py preview ID [ID..]   mockups and a contact sheet only, changes nothing live
  python3 swap.py go ID [ID..] | all  swap listings end to end; safe to run again; backs up to swap_backup/ first
  python3 swap.py check               read-only audit, writes swap_result.json (no costs in it)
  python3 swap.py announce            update the shop announcement
  python3 swap.py relink [ID..]       link unsynced sizes to the NEW garments, front and back prints only
"""
import html, io, json, os, re, sys, time
import requests
from publish import load, Etsy
HERE = os.path.dirname(os.path.abspath(__file__)); TMP = '/tmp/swap'; os.makedirs(TMP, exist_ok=True)
SPEC = json.load(open(os.path.join(HERE, 'swap_spec.json'))); LST = SPEC['listings']; STATE = os.path.join(HERE, 'swap_state.json')
PF = 'https://api.printful.com'; RAW = 'https://raw.githubusercontent.com/Koreyg3272/hills-and-hymns-assets/main/'
HD = {'Authorization': 'Bearer ' + load()['PRINTFUL_TOKEN'], 'X-PF-Store-Id': '19160286'}
N = {'2XL': '2X', '3XL': '3X', '4XL': '4X'}; READY = 1538663313599
norm = lambda s: N.get(str(s).split()[0], str(s).split()[0])


def pf(m, path, **kw):
    for _ in range(15):
        r = requests.request(m, PF + path, headers=HD, timeout=180, **kw)
        if r.status_code == 429:
            w = r.headers.get('retry-after', ''); time.sleep((int(w) if w.isdigit() else 61) + 1); continue
        if r.status_code >= 500: time.sleep(12); continue
        j = r.json()
        if r.status_code >= 300: raise RuntimeError(f'{m} {path} {r.status_code} {str(j)[:400]}')
        return j['result']
    raise RuntimeError(f'{m} {path}: gave up after retries')


_size = {}
def size_of(vid):
    if not _size:
        for pid in (970, 839, 753, 586, 844, 146, 145):
            for v in pf('GET', f'/products/{pid}')['variants']: _size[v['id']] = norm(v['size'])
    return _size.get(vid)


_sync = {}
def sync_product(L):
    if not _sync:
        off = 0
        while True:
            r = pf('GET', '/sync/products', params={'limit': 100, 'offset': off})
            for p in r: _sync[str(p['external_id'])] = p['id']
            off += 100
            if len(r) < 100: break
    return pf('GET', f'/sync/products/{_sync[str(L)]}')


def vsize(v): return size_of(v.get('variant_id')) or norm((v.get('sku') or '-').split('-')[-1])


_area = {}
def areas(pid, vid, tech):
    if (pid, tech) not in _area: _area[pid, tech] = pf('GET', f'/mockup-generator/printfiles/{pid}', params={'technique': tech})
    r = _area[pid, tech]; P = {x['printfile_id']: x for x in r['printfiles']}
    pl = next(x for x in r['variant_printfiles'] if x['variant_id'] == vid)['placements']
    return {k: (P[i]['width'], P[i]['height'], P[i].get('dpi') or 150) for k, i in pl.items() if i in P}, r.get('option_groups') or [], r.get('options') or []


def fit(aw, ah, iw, ih, top=False):
    s = min(aw / iw, ah / ih); w, h = round(iw * s), round(ih * s)
    return {'area_width': aw, 'area_height': ah, 'width': w, 'height': h, 'left': (aw - w) // 2, 'top': 0 if top else (ah - h) // 2}


def files(it, vid):
    """Only two placements exist on every item now: the Sunrise Cross on the front, the artwork on the back."""
    back = RAW + f"back-prints/{it['back']}.png"
    if it['garment'] == 'tee':
        return [{'type': 'embroidery_chest_left', 'url': RAW + 'front/embroidery-sunrise-cross-1.75in.png'}, {'type': 'back', 'url': back}]
    a, _, _ = areas(it['pid'], vid, 'DTG'); fw, fh, fd = a['front']; bw, bh, bd = a['back']
    w = round(3.5 * fd); h = round(w * 739 / 1050); left = min(round(fw * .74 - w / 2), fw - w)
    sc = min(12 * bd / 3600, bw / 3600, bh / 4800)
    if it['kind'] == 'hoodie' and it.get('design') != 'be-the-light': sc *= .88     # Dec 18: keep the art clear of the hood
    W, H = round(3600 * sc), round(4800 * sc); top = bh - H if sc < min(12 * bd / 3600, bw / 3600, bh / 4800) else 0
    return [{'type': 'front', 'url': RAW + f"front/chest-sunrise-cross-print-{it['logo']}-3.5in.png", 'position': {'area_width': fw, 'area_height': fh, 'width': w, 'height': h, 'left': left, 'top': round(1.6 * fd)}},
            {'type': 'back', 'url': back, 'position': {'area_width': bw, 'area_height': bh, 'width': W, 'height': H, 'left': (bw - W) // 2, 'top': top}}]


def options(it): return [{'id': 'embroidery_type', 'value': 'flat'}, {'id': 'thread_colors_chest_left', 'value': [it['thread']]}] if it['garment'] == 'tee' else []


def medium(L, it):
    if 'variants' in it: return it['variants']['M']
    return next(v['variant_id'] for v in sync_product(L)['sync_variants'] if vsize(v) == 'M')


def mockups(L, it):
    """Back and front photos, no side view. Returns {'back': path, 'front': path}."""
    out = {k: f'{TMP}/{L}-{k}.jpg' for k in ('back', 'front')}
    if all(os.path.exists(p) for p in out.values()): return out
    vid = medium(L, it); tee = it['garment'] == 'tee'; tech = 'EMBROIDERY' if tee else 'DTG'; a, groups, opts = areas(it['pid'], vid, tech); fl = []
    for f in files(it, vid):
        dims = {'embroidery_chest_left': (555, 348), 'back': (3600, 4800)}.get(f['type'])
        fl.append({'placement': f['type'], 'image_url': f['url'], 'position': f.get('position') or fit(a[f['type']][0], a[f['type']][1], *dims)})
    base = {'variant_ids': [vid], 'format': 'jpg', 'technique': tech, 'files': fl}
    if tee: base['product_options'] = {'thread_colors_chest_left': [it['thread']]}
    g = next((x for x in ('Ghost', 'Flat') if x in groups), None); o = [x for x in ('Front', 'Back') if x in opts]
    tries = ([dict(base, width=2000, option_groups=[g], **({'options': o} if o else {}))] if g else []) + [dict(base, width=2000), base]; err = None
    for b in tries:
        try:
            key = pf('POST', f"/mockup-generator/create-task/{it['pid']}", json=b)['task_key']
            for _ in range(90):
                time.sleep(5); t = pf('GET', '/mockup-generator/task', params={'task_key': key})
                if t['status'] == 'completed': break
                if t['status'] == 'failed': raise RuntimeError(str(t)[:300])
            v = {}; guess = {}
            for m in t['mockups']:              # Printful can label a combined mockup with either placement, so trust the file name first
                for u, lab in [(m['mockup_url'], m['placement'])] + [(x['url'], x['title']) for x in m.get('extra') or []]:
                    nm = u.rsplit('/', 1)[-1].lower(); lab = lab.lower()
                    k = 'back' if '-back-' in nm else 'front' if '-front-' in nm else None
                    if k: v.setdefault(k, u)
                    else: guess.setdefault('back' if lab == 'back' else 'front' if lab in ('front', 'embroidery_chest_left') else '', u)
            for k in ('back', 'front'): v.setdefault(k, guess.get(k))
            v = {k: u for k, u in v.items() if u}
            if {'back', 'front'} <= set(v):
                for k in out: open(out[k], 'wb').write(requests.get(v[k], timeout=120).content)
                return out
            err = f'views {list(v)}'
        except RuntimeError as x: err = str(x)
        time.sleep(8)
    raise RuntimeError(f'{L} mockups: {err}')


def link(L, it, only_unsynced=False):
    """Point every size at the new garment with front and back files only, then read it back."""
    p = sync_product(L); want = it['price']; bad = []
    for v in p['sync_variants']:
        s = vsize(v)
        if s not in want or (only_unsynced and v.get('synced')): continue
        vid = it['variants'][s] if 'variants' in it else v['variant_id']
        live = {('front' if f['type'] == 'default' else f['type']) for f in v.get('files') or [] if f['type'] != 'preview'}
        if v.get('synced') and v['variant_id'] == vid and live == {f['type'] for f in files(it, vid)} and v.get('retail_price') == f'{want[s]:.2f}': continue
        body = {'variant_id': vid, 'retail_price': f'{want[s]:.2f}', 'files': files(it, vid)}
        if options(it): body['options'] = options(it)
        pf('PUT', f"/sync/variant/{v['id']}", json=body); time.sleep(6.3)
    for k in range(3):
        bad = audit(L, it)
        if not any('sleeve' in b for b in bad): break
        for v in sync_product(L)['sync_variants']:      # files were merged instead of replaced: clear the link, then set it again
            if vsize(v) in want and any('sleeve' in f['type'] for f in v['files']):
                pf('DELETE', f"/sync/variant/{v['id']}"); time.sleep(6.3); s = vsize(v); vid = it['variants'][s] if 'variants' in it else v['variant_id']
                body = {'variant_id': vid, 'retail_price': f'{want[s]:.2f}', 'files': files(it, vid)}
                if options(it): body['options'] = options(it)
                pf('PUT', f"/sync/variant/{v['id']}", json=body); time.sleep(6.3)
    if bad: raise RuntimeError(f'{L} link: {bad}')


def audit(L, it):
    bad = []; seen = set()
    for v in sync_product(L)['sync_variants']:
        s = vsize(v)
        if s not in it['price']: continue
        seen.add(s); ty = {('front' if f['type'] == 'default' else f['type']) for f in v.get('files') or [] if f['type'] != 'preview'}
        if not v.get('synced'): bad.append(f'{s} not synced')
        if 'variants' in it and v['variant_id'] != it['variants'][s]: bad.append(f"{s} garment {v['variant_id']}")
        if any('sleeve' in t for t in ty): bad.append(f'{s} sleeve file')
        if ty != {'embroidery_chest_left' if it['garment'] == 'tee' else 'front', 'back'}: bad.append(f'{s} files {sorted(ty)}')
        if v.get('retail_price') != f"{it['price'][s]:.2f}": bad.append(f"{s} price {v.get('retail_price')}")
    if seen != set(it['price']): bad.append(f'sizes {sorted(seen)}')
    return bad


def RULE(): return [float(x) for x in os.environ['SWAP_RULE'].split(',')]


def estimate(L, it):
    """Compares Printful's own cost estimate (no order is made) with the shop's private rule from SWAP_RULE=keep,fixed,shipping,floor."""
    keep, fixed, charged, _ = RULE()
    vs = {vsize(v): v['id'] for v in sync_product(L)['sync_variants']}; out = {}
    for s in list(it['price']):
        c = pf('POST', '/orders/estimate-costs', json={'recipient': {'address1': '19749 Dearborn St', 'city': 'Chatsworth', 'state_code': 'CA', 'country_code': 'US', 'zip': '91311'}, 'items': [{'sync_variant_id': vs[s], 'quantity': 1}]})['costs']
        g = float(c['subtotal']); h = float(c['shipping']); out[s] = dict(item=g, ship=h, digitization=float(c.get('digitization') or 0), left=round(keep * (it['price'][s] + charged) - fixed - g - h, 2)); time.sleep(1)
    return out


def etsy_price(e, L, it):
    inv = e.get(f'/listings/{L}/inventory'); prods = []
    for p in inv['products']:
        s = next(norm(v['values'][0]) for v in p['property_values'] if 'size' in v['property_name'].lower())
        if s not in it['price']: continue               # The Way sweatshirt: this garment has no 3X
        o = p['offerings'][0]
        prods.append({'sku': p['sku'], 'property_values': [{k: v[k] for k in ('property_id', 'property_name', 'scale_id', 'value_ids', 'values') if v.get(k) is not None} for v in p['property_values']],
                      'offerings': [{'price': it['price'][s], 'quantity': 10, 'is_enabled': True, 'readiness_state_id': o.get('readiness_state_id') or READY}]})
    if len(prods) != len(it['price']): raise RuntimeError(f'{L} inventory has {len(prods)} sizes, expected {len(it["price"])}')
    e.call('PUT', f'/listings/{L}/inventory', json=dict(products=prods, **{k: inv.get(k) or [] for k in ('price_on_property', 'quantity_on_property', 'sku_on_property')}))


def new_text(desc, it):
    t = [x for x in html.unescape(desc).replace('\r', '').split('\n') if not x.startswith('• Left sleeve')]
    if 'block' in it:
        a = next(i for i, x in enumerate(t) if x.startswith(('THE HOODIE', 'THE SWEATSHIRT'))); b = next(i for i in range(a, len(t)) if not t[i].strip()); t[a:b] = it['block']
    return '\n'.join(t)


def etsy_text(e, L, it):
    l = e.get(f'/listings/{L}'); d = {'description': new_text(l['description'], it)}
    if 'title' in it:
        old, new = it['tag']; d['title'] = it['title']; d['tags'] = ','.join(new if t.lower() == old else t for t in l['tags']); d['materials'] = it['materials']
    e.call('PATCH', f'/shops/{e.shop}/listings/{L}', data=d)


def etsy_photos(e, L, it, shots):
    old = [i['listing_image_id'] for i in e.get(f'/listings/{L}/images')['results']]
    chart = f"{TMP}/size-{it['chart']}.jpg"
    if not os.path.exists(chart): open(chart, 'wb').write(open(os.path.join(HERE, 'sizes', f"size-{it['chart']}.jpg"), 'rb').read())
    for rank, (fn, alt) in enumerate(zip((shots['back'], shots['front'], chart), it['alt']), 1):
        e.call('POST', f'/shops/{e.shop}/listings/{L}/images', files={'image': (os.path.basename(fn), open(fn, 'rb').read(), 'image/jpeg')}, data={'rank': rank, 'alt_text': alt[:250]})
    for i in old: e.call('DELETE', f'/shops/{e.shop}/listings/{L}/images/{i}')


def state(): return json.load(open(STATE)) if os.path.exists(STATE) else {}
def save(s): json.dump(s, open(STATE, 'w'), indent=1)


def backup(L):
    """Keeps the old listing, prices, photos and Printful links so the swap can be undone."""
    d = os.path.join(HERE, 'swap_backup', L); fn = os.path.join(d, 'before.json')
    if os.path.exists(fn): return
    os.makedirs(d, exist_ok=True); e = Etsy(load()); im = e.get(f'/listings/{L}/images')['results']
    b = dict(listing=e.get(f'/listings/{L}'), inventory=e.get(f'/listings/{L}/inventory'), images=im, printful=sync_product(L))
    for i in im: open(os.path.join(d, f"photo-{i['rank']}.jpg"), 'wb').write(requests.get(i['url_fullxfull'], timeout=120).content)
    json.dump(b, open(fn, 'w'), indent=1)


def go(L):
    it = LST[L]; st = state(); d = st.setdefault(L, {})
    if d.get('done'): print(L, 'already done'); return
    RULE()
    shots = mockups(L, it)                              # nothing live changes until the photos exist
    backup(L); link(L, it)
    d['cost'] = estimate(L, it); save(st)
    keep, fixed, charged, floor = RULE(); low = [s for s, c in d['cost'].items() if c['left'] < floor]
    if low:                                             # a size misses the rule: raise only that size to the next .99 that clears it
        import math
        for s in low:
            c = d['cost'][s]; need = (floor + fixed + c['item'] + c['ship']) / keep - charged
            it['price'][s] = max(it['price'][s], math.ceil(need - .99) + .99)
        d.setdefault('raised', {}).update({s: it['price'][s] for s in low}); json.dump(SPEC, open(os.path.join(HERE, 'swap_spec.json'), 'w'), indent=1)
        link(L, it); d['cost'] = estimate(L, it); save(st)
    low = [s for s, c in d['cost'].items() if c['left'] < RULE()[3]]
    if low: raise RuntimeError(f"{L} Printful is linked but the Etsy price was NOT changed, below the rule: {d['cost']}")
    e = Etsy(load()); etsy_price(e, L, it); etsy_text(e, L, it)
    if not d.get('photos'): etsy_photos(e, L, it, shots); d['photos'] = True; save(st)
    d['done'] = True; save(st); print(L, it['name'], it['kind'], it['color'], 'done', d['cost'], flush=True)


def sheet(ids):
    from PIL import Image, ImageDraw
    T = 420; im = Image.new('RGB', (2 * T * min(3, len(ids)), (T + 24) * -(-len(ids) // 3)), 'white'); dr = ImageDraw.Draw(im)
    for k, L in enumerate(ids):
        x, y = (k % 3) * 2 * T, (k // 3) * (T + 24); dr.text((x + 6, y + 5), f"{LST[L]['name']} {LST[L]['kind']} {LST[L]['color']}", fill='black')
        for j, s in enumerate(('back', 'front')): im.paste(Image.open(f'{TMP}/{L}-{s}.jpg').convert('RGB').resize((T, T)), (x + j * T, y + 24))
    im.save(f'{TMP}/sheet.jpg', quality=88); print(f'{TMP}/sheet.jpg')


def check():
    e = Etsy(load()); res = {}; act = e.get(f'/shops/{e.shop}/listings', params={'state': 'active', 'limit': 100})['results']; on = {str(l['listing_id']) for l in act}
    for L, it in LST.items():
        l = e.get(f'/listings/{L}'); inv = e.get(f'/listings/{L}/inventory')['products']; im = sorted(e.get(f'/listings/{L}/images')['results'], key=lambda i: i['rank']); bad = audit(L, it)
        pr = {next(norm(v['values'][0]) for v in p['property_values'] if 'size' in v['property_name'].lower()): p['offerings'][0]['price']['amount'] / p['offerings'][0]['price']['divisor'] for p in inv}
        if pr != it['price']: bad.append(f'etsy prices {pr}')
        ds = html.unescape(l['description'])
        if '16:15' in ds and it['design'] != 'go-ye': bad.append('text still names the sleeve verse')
        if 'Left sleeve' in ds: bad.append('text still has the sleeve line')
        if it['garment'] == 'fleece' and 'comfort colors' in (ds + l['title'] + ','.join(l['tags'])).lower(): bad.append('still says Comfort Colors')
        if 'title' in it and html.unescape(l['title']) != it['title']: bad.append('title')
        if len(im) != 3 or 'back view' not in (im[0].get('alt_text') or '') or 'front view' not in (im[1].get('alt_text') or ''): bad.append(f'{len(im)} photos, order {[(i.get("alt_text") or "")[-20:] for i in im]}')
        if L not in on: bad.append('not active')
        res[L] = dict(name=it['name'], kind=it['kind'], color=it['color'], price=it['price'], ok=not bad, problems=bad, images=[i['url_fullxfull'] for i in im])
        print(L, it['name'][:20], it['kind'], it['color'], 'OK' if not bad else bad, flush=True)
    json.dump(dict(active=len(on), listings=res), open(os.path.join(HERE, 'swap_result.json'), 'w'), indent=1); print('active', len(on), '| ok', sum(r['ok'] for r in res.values()), 'of', len(res))


if __name__ == '__main__':
    c, a = sys.argv[1], sys.argv[2:]
    if a == ['all'] or (c == 'relink' and not a): a = list(LST)
    if c == 'preview':
        for L in a: mockups(L, LST[L]); print(L, LST[L]['pid'], {k: v for k, v in areas(LST[L]['pid'], medium(L, LST[L]), 'EMBROIDERY' if LST[L]['garment'] == 'tee' else 'DTG')[0].items() if 'front' in k or k == 'back' or 'chest' in k}, flush=True)
        sheet(a)
    elif c == 'go':
        fail = []
        for L in a:
            try: go(L)
            except Exception as x: fail.append(L); print(L, 'FAILED', repr(x)[:500], flush=True)
        print('finished', len(a) - len(fail), 'failed', fail)
    elif c == 'check': check()
    elif c == 'announce': e = Etsy(load()); e.call('PUT', f'/shops/{e.shop}', data={'announcement': SPEC['announcement']}); print(e.get(f'/shops/{e.shop}')['announcement'][:120])
    elif c == 'relink':
        for L in a: link(L, LST[L], only_unsynced=True); print(L, 'linked', flush=True)
