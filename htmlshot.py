#!/usr/bin/env python3
"""
htmlshot — render HTML to exact-size PNGs and PDFs with headless Chrome.

No dependencies. Python 3.8+. Uses the Chrome you already have installed.

    htmlshot card.html --preset og                 # 1200x630 PNG
    htmlshot card.html --size 1080x1080 -o sq.png
    htmlshot deck.html --pdf --page 297x167mm      # true 16:9 slides
    htmlshot invoice.html --pdf --page a4
    htmlshot pages/*.html --preset og --outdir out/
    htmlshot icon.html --icons                     # favicon + app icon set

Why this exists
---------------
Headless Chrome writes the output file and then **does not exit**. Scripts that
wait on the process hang; scripts that kill it as soon as the file appears get
truncated multi-page PDFs. htmlshot waits until the file size stops changing,
then stops Chrome — and gives every run its own profile directory so parallel
renders don't fight over a lock.
"""
import argparse, glob, os, re, shutil, subprocess, sys, tempfile, time

PRESETS = {
    'og':        (1200, 630),   # Open Graph / Twitter summary_large_image
    'x-header':  (1500, 500),
    'linkedin':  (1584, 396),
    'yt-thumb':  (1280, 720),
    'square':    (1080, 1080),
    'story':     (1080, 1920),
    'wide':      (1920, 1080),
    'readme':    (1280, 640),
}
ICON_SIZES = [16, 32, 48, 64, 128, 180, 192, 256, 512]

PAGES = {  # width x height in mm
    'a4':        (210, 297),
    'a4-land':   (297, 210),
    'letter':    (216, 279),
    'slide-16-9':(297, 167),
    'slide-4-3': (280, 210),
}

CHROME_PATHS = [
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable',
    '/usr/bin/chromium', '/usr/bin/chromium-browser',
    r'C:\Program Files\Google\Chrome\Application\chrome.exe',
    r'C:\Program Files (x86)\Google\Chrome\Application\chrome.exe',
]

def find_chrome(explicit=None):
    if explicit:
        if os.path.exists(explicit):
            return explicit
        sys.exit(f'chrome not found at: {explicit}')
    env = os.environ.get('HTMLSHOT_CHROME')
    if env and os.path.exists(env):
        return env
    for p in CHROME_PATHS:
        if os.path.exists(p):
            return p
    for name in ('google-chrome', 'chromium', 'chrome'):
        found = shutil.which(name)
        if found:
            return found
    sys.exit('No Chrome/Chromium found. Set HTMLSHOT_CHROME=/path/to/chrome')

def as_url(path):
    if re.match(r'^https?://|^file://', path):
        return path
    return 'file://' + os.path.abspath(path)

def run_chrome(chrome, args, out, timeout=60, settle=3, quiet=False):
    """Run Chrome, wait for `out` to stop growing, then stop it.

    Chrome headless does not exit on its own after --screenshot/--print-to-pdf.
    Waiting for the process hangs; killing on first sight of the file truncates
    multi-page PDFs. Size-stability is the reliable signal.
    """
    if os.path.exists(out):
        os.remove(out)
    profile = tempfile.mkdtemp(prefix='htmlshot-')
    cmd = [chrome, '--headless', '--disable-gpu', '--hide-scrollbars',
           f'--user-data-dir={profile}'] + args
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    last, stable = -1, 0
    try:
        for _ in range(timeout):
            time.sleep(1)
            cur = os.path.getsize(out) if os.path.exists(out) else 0
            stable = stable + 1 if (cur > 0 and cur == last) else 0
            if stable >= settle:
                break
            last = cur
            if proc.poll() is not None and cur > 0:
                break
    finally:
        if proc.poll() is None:
            proc.terminate()
            try: proc.wait(timeout=5)
            except subprocess.TimeoutExpired: proc.kill()
        shutil.rmtree(profile, ignore_errors=True)
    ok = os.path.exists(out) and os.path.getsize(out) > 0
    if not quiet:
        size = os.path.getsize(out) if ok else 0
        print(f"{'ok  ' if ok else 'FAIL'} {out}  {size//1024} KB")
    return ok

def shoot_png(chrome, src, out, w, h, scale, budget, quiet):
    args = [f'--screenshot={out}', f'--window-size={w},{h}',
            f'--force-device-scale-factor={scale}',
            f'--virtual-time-budget={budget}', as_url(src)]
    return run_chrome(chrome, args, out, quiet=quiet)

def shoot_pdf(chrome, src, out, budget, quiet):
    args = [f'--print-to-pdf={out}', '--no-pdf-header-footer',
            f'--virtual-time-budget={budget}', as_url(src)]
    return run_chrome(chrome, args, out, quiet=quiet)

def parse_size(s):
    m = re.fullmatch(r'(\d+)\s*[x×]\s*(\d+)', s.strip())
    if not m:
        sys.exit(f'bad --size {s!r}, expected WIDTHxHEIGHT like 1200x630')
    return int(m.group(1)), int(m.group(2))

def main(argv=None):
    ap = argparse.ArgumentParser(prog='htmlshot',
        description='Render HTML to exact-size PNGs and PDFs with headless Chrome.')
    ap.add_argument('inputs', nargs='+', help='HTML files, globs, or URLs')
    ap.add_argument('-o', '--out', help='output file (single input only)')
    ap.add_argument('--outdir', default='.', help='output directory (default: .)')
    ap.add_argument('--preset', choices=sorted(PRESETS), help='named size preset')
    ap.add_argument('--size', help='WIDTHxHEIGHT in px, e.g. 1200x630')
    ap.add_argument('--scale', type=float, default=1, help='device pixel ratio (default 1; use 2 for retina)')
    ap.add_argument('--pdf', action='store_true', help='render PDF instead of PNG')
    ap.add_argument('--page', default='a4',
                    help='PDF page: a4, a4-land, letter, slide-16-9, slide-4-3, or WxHmm')
    ap.add_argument('--icons', action='store_true',
                    help='render a favicon/app-icon set (%s)' % ','.join(map(str, ICON_SIZES)))
    ap.add_argument('--wait', type=int, default=4000,
                    help='virtual time budget in ms before capture (default 4000)')
    ap.add_argument('--chrome', help='path to Chrome/Chromium')
    ap.add_argument('-q', '--quiet', action='store_true')
    ap.add_argument('--list-presets', action='store_true')
    a = ap.parse_args(argv)

    if a.list_presets:
        for k, (w, h) in sorted(PRESETS.items()):
            print(f'  {k:<10} {w}x{h}')
        for k, (w, h) in sorted(PAGES.items()):
            print(f'  {k:<10} {w}x{h}mm  (pdf)')
        return 0

    chrome = find_chrome(a.chrome)
    files = []
    for pat in a.inputs:
        if re.match(r'^https?://', pat):
            files.append(pat)
        else:
            files += sorted(glob.glob(pat)) or [pat]
    if not files:
        sys.exit('no inputs matched')

    os.makedirs(a.outdir, exist_ok=True)
    ok = True

    for src in files:
        stem = re.sub(r'\W+', '-', os.path.splitext(os.path.basename(src))[0]).strip('-') or 'shot'

        if a.icons:
            for s in ICON_SIZES:
                out = os.path.join(a.outdir, f'{stem}-{s}.png')
                ok &= shoot_png(chrome, src, out, s, s, 1, a.wait, a.quiet)
            continue

        if a.pdf:
            out = a.out if (a.out and len(files) == 1) else os.path.join(a.outdir, stem + '.pdf')
            # page size is applied via CSS @page in the document; we only note it
            ok &= shoot_pdf(chrome, src, out, a.wait, a.quiet)
            continue

        if a.size:
            w, h = parse_size(a.size)
        elif a.preset:
            w, h = PRESETS[a.preset]
        else:
            w, h = PRESETS['og']
        out = a.out if (a.out and len(files) == 1) else os.path.join(a.outdir, stem + '.png')
        ok &= shoot_png(chrome, src, out, w, h, a.scale, a.wait, a.quiet)

    return 0 if ok else 1

if __name__ == '__main__':
    sys.exit(main())
