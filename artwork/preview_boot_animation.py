#!/usr/bin/env python3
"""Render the production Plymouth choreography for review, without booting."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import re
import subprocess

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
THEME = ROOT / 'system_files/usr/share/plymouth/themes/moos'


def js_source(text):
    """The shipped script uses Plymouth's implicit arrays and fun syntax."""
    arrays = sorted(set(re.findall(r"^\s*(\w+)\[[^\]]+\]\s*=", text, re.MULTILINE)))
    declarations = "".join(f"var {name} = [];\n" for name in arrays)
    return declarations + re.sub(r"\bfun\s+", "function ", text)


# Record the sprites from the actual callback. Keep all geometry, timing,
# visibility and handoff decisions in moos.script, including future changes.
RECORD = r"""
const vm = require('node:vm');
const {source, sizes, width, height, count, mode} =
    JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const layers = [];
function picture(name, w, h) {
    return {name, w, h, GetWidth:()=>w, GetHeight:()=>h,
            Scale:(x,y)=>picture(name,x,y)};
}
function Sprite(image) {
    const layer = {image, x:0, y:0, z:0, opacity:1,
        SetImage(value){this.image=value;}, SetX(value){this.x=value;},
        SetY(value){this.y=value;}, SetZ(value){this.z=value;},
        SetOpacity(value){this.opacity=value;}};
    layers.push(layer);
    return layer;
}
const context = {Sprite, Image:name=>picture(name,...sizes[name]),
    Window:{GetWidth:()=>width, GetHeight:()=>height,
            SetBackgroundTopColor:()=>{}, SetBackgroundBottomColor:()=>{}},
    Math:{Cos:Math.cos, Sin:Math.sin},
    Plymouth:{GetMode:()=>mode, SetRefreshRate:v=>context.fps=v,
        SetRefreshFunction:f=>context.refreshCallback=f,
        SetQuitFunction:f=>context.quitCallback=f, SetMessageFunction:()=>{},
        SetDisplayPasswordFunction:()=>{}, SetDisplayNormalFunction:()=>{}}};
vm.runInNewContext(source,context,{timeout:1000});
const frames = [];
const fps = context.fps;
if (!count) context.quitCallback();
for (let index=0; index<(count || 1); ++index) {
    if (index) context.refreshCallback();
    frames.push(layers.filter(l=>l.image && l.opacity>0).sort((a,b)=>a.z-b.z)
                      .map(l=>({...l})));
}
process.stdout.write(JSON.stringify({fps,frames}));
"""


def timeline(width, height, count, mode='boot'):
    sizes = {}
    for path in THEME.glob('*.png'):
        with Image.open(path) as image:
            sizes[path.name] = image.size
    spec = dict(source=js_source((THEME / 'moos.script').read_text()), sizes=sizes,
                width=width, height=height, count=count, mode=mode)
    return json.loads(subprocess.check_output(
        ['node', '-e', RECORD], input=json.dumps(spec), text=True, timeout=15))


@lru_cache(maxsize=32)
def asset(name, width, height):
    with Image.open(THEME / name) as image:
        return image.convert('RGBA').resize((width, height), Image.Resampling.LANCZOS)


def compose(width, height, layers):
    frame = Image.new('RGBA', (width, height), '#0a101b')
    for layer in layers:
        info = layer['image']
        image = asset(info['name'], max(1, round(info['w'])), max(1, round(info['h'])))
        if layer['opacity'] < 1:
            image = image.copy()
            image.putalpha(image.getchannel('A').point(lambda a: a * layer['opacity']))
        frame.alpha_composite(image, (round(layer['x']), round(layer['y'])))
    return frame


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--width', type=int, default=1920)
    parser.add_argument('--height', type=int, default=1080)
    parser.add_argument('--out', type=Path, required=True, help='review artifact directory')
    parser.add_argument('--frames', type=int, default=0, help='frame count, zero renders only the settled handoff')
    parser.add_argument('--mode', choices=['boot', 'reboot', 'shutdown'], default='boot')
    args = parser.parse_args()
    w, h = args.width, args.height
    if not (0 < w <= 8192 and 0 < h <= 8192 and 0 <= args.frames <= 300):
        parser.error('expected 1..8192 pixels per axis and 0..300 frames')
    scene = timeline(w, h, args.frames, args.mode)
    args.out.mkdir(parents=True, exist_ok=True)
    for index, layers in enumerate(scene['frames']):
        name = f'{args.mode}-{index:03d}' if args.frames else f'composition-{w}x{h}'
        compose(w, h, layers).save(args.out / f'{name}.png')
    print(f"Review composition at {scene['fps']} fps. Native rendering and boot require separate proof.")


if __name__ == '__main__':
    main()
