"""Lightweight original 3D technical diagrams, rendered locally without model downloads.

This is a stylized, topic-specific renderer, not a photorealistic text-to-video model.
Geometry is projected and shaded in Python; FFmpeg encodes a bounded frame stream.
"""

import math
import os
from pathlib import Path
import subprocess
import tempfile
import imageio_ffmpeg
from PIL import Image, ImageDraw
from .video_editor import Cancelled, font, wrap_text


def dot(a, b):
    return sum(x*y for x, y in zip(a, b))


def cross(a, b):
    return (a[1]*b[2]-a[2]*b[1], a[2]*b[0]-a[0]*b[2], a[0]*b[1]-a[1]*b[0])


def unit(vector):
    length = math.sqrt(dot(vector, vector)) or 1
    return tuple(v/length for v in vector)


class Camera:
    def __init__(self, width, height, azimuth, zoom=1):
        self.width, self.height = width, height
        self.view = unit((math.cos(azimuth)*6, math.sin(azimuth)*6, 4.4))
        self.right = unit(cross((0, 0, 1), self.view))
        self.up = cross(self.view, self.right)
        self.focal = min(width, height)*1.55*zoom

    def project(self, point):
        depth = 7.5-dot(point, self.view)
        factor = self.focal/max(1, depth)
        return (self.width*.5+dot(point, self.right)*factor,
                self.height*.53-dot(point, self.up)*factor)


def box(center, size, color):
    x, y, z = center
    a, b, c = [v/2 for v in size]
    p = [(x+dx*a, y+dy*b, z+dz*c) for dx, dy, dz in
         [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]]
    return [([p[i] for i in face], color) for face in
            [(0,3,2,1),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7),(4,5,6,7)]]


def cylinder(center, radius, height, color, sides=16):
    x, y, z = center
    bottom = [(x+radius*math.cos(i*math.tau/sides), y+radius*math.sin(i*math.tau/sides), z-height/2) for i in range(sides)]
    top = [(px, py, z+height/2) for px, py, _ in bottom]
    return [(top, color), (list(reversed(bottom)), color)] + [
        ([bottom[i], bottom[(i+1)%sides], top[(i+1)%sides], top[i]], color) for i in range(sides)]


def transform(point, tilt, elevation):
    x, y, z = point
    return (x*math.cos(tilt)+z*math.sin(tilt), y, -x*math.sin(tilt)+z*math.cos(tilt)+elevation)


def model(t, kind):
    """A generic educational quadcopter, without dimensions or a build blueprint."""
    faces = []
    separation = (.5-.5*math.cos(min(1,t/2)*math.pi))*.65 if kind == "inside" else 0
    faces += box((0, 0, .08+separation), (.82, 1.05, .22), (199, 219, 233))
    faces += box((0, 0, -.16-separation*.6), (.54, .75, .24), (30, 116, 156))
    if kind == "inside":
        faces += box((0, 0, .08), (.52, .58, .05), (50, 194, 153))
        faces += box((0, 0, .13), (.19, .19, .06), (31, 40, 53))
        for i in range(4):
            faces += box((-.19+i*.12, .18, .12), (.06, .10, .04), (232, 181, 74))
    faces += cylinder((0, -.49, -.24), .16, .18, (22, 34, 47))
    for n, (x, y) in enumerate([(-1.05,-1.05),(1.05,-1.05),(1.05,1.05),(-1.05,1.05)]):
        # Two thin arm segments give the familiar X-frame silhouette.
        arm = box((0, 0, 0), (1.49, .16, .13), (60, 77, 94))
        angle = math.atan2(y, x)
        for points, color in arm:
            faces.append(([(px*math.cos(angle)-py*math.sin(angle)+x/2,
                            px*math.sin(angle)+py*math.cos(angle)+y/2, pz) for px,py,pz in points], color))
        faces += cylinder((x, y, .08), .17, .23, (45, 59, 74))
        faces += cylinder((x, y, .20), .12, .04, (71, 216, 194) if n%2 else (244, 173, 82))
        # Visible blades plus a thin ring suggest spinning without sampling strobe artifacts.
        spin = t*11*(-1 if n%2 else 1)+n
        for k in (0, math.pi):
            a = spin+k
            blade = [(x+.07*math.cos(a)+.045*math.sin(a), y+.07*math.sin(a)-.045*math.cos(a), .24),
                     (x+.66*math.cos(a)+.075*math.sin(a), y+.66*math.sin(a)-.075*math.cos(a), .24),
                     (x+.67*math.cos(a)-.035*math.sin(a), y+.67*math.sin(a)+.035*math.cos(a), .24),
                     (x+.07*math.cos(a)-.025*math.sin(a), y+.07*math.sin(a)+.025*math.cos(a), .24)]
            faces.append((blade, (88, 114, 133)))
    return faces


def arrow(draw, a, b, color, width=6):
    draw.line((a,b), fill=color, width=width)
    angle = math.atan2(b[1]-a[1], b[0]-a[0])
    length = width*3
    draw.polygon([b, (b[0]-length*math.cos(angle-.4), b[1]-length*math.sin(angle-.4)),
                  (b[0]-length*math.cos(angle+.4), b[1]-length*math.sin(angle+.4))], fill=color)


def frame(scene, t, duration, size):
    width, height = size
    portrait = height > width
    scale = min(size)/1080
    azimuth = -1.08 + (.20*math.sin(t*.22) if scene["animation"] == "reveal" else .04*math.sin(t*.25))
    camera = Camera(width, height, azimuth, 1.1 if scene["animation"] == "thrust" else 1)
    kind = scene["animation"]
    image = Image.new("RGB", size, (8, 17, 29))
    draw = ImageDraw.Draw(image)
    # Perspective floor, with forward motion visible in the tilt scene.
    shift = (t*.7)%1 if kind == "tilt" else 0
    for n in range(-9, 10):
        color = (24, 46, 63) if n else (38, 79, 96)
        draw.line([camera.project((n-shift,-9,-.95)), camera.project((n-shift,9,-.95))], fill=color, width=1)
        draw.line([camera.project((-9,n,-.95)), camera.project((9,n,-.95))], fill=color, width=1)
    elevation = .06*math.sin(t*1.8)
    if kind == "balance":
        elevation += .3*math.sin(t*.65)
    tilt = .26*min(1,t/1.5) if kind == "tilt" else .025*math.sin(t*1.5)
    light = unit((-.4, -.6, 1))
    faces = [(list(map(lambda p: transform(p, tilt, elevation), points)), color) for points,color in model(t,kind)]
    faces.sort(key=lambda item: sum(dot(p,camera.view) for p in item[0])/len(item[0]))
    for points, color in faces:
        normal = unit(cross(tuple(points[1][i]-points[0][i] for i in range(3)), tuple(points[2][i]-points[0][i] for i in range(3))))
        brightness = .55+.45*max(0,dot(normal,light))
        shade = tuple(int(c*brightness) for c in color)
        draw.polygon([camera.project(p) for p in points], fill=shade)
    # Rotor discs clarify the full swept area, rather than implying static wings.
    for x,y in [(-1.05,-1.05),(1.05,-1.05),(1.05,1.05),(-1.05,1.05)]:
        ring = [camera.project(transform((x+.66*math.cos(i*math.tau/36),y+.66*math.sin(i*math.tau/36),.245),tilt,elevation)) for i in range(37)]
        draw.line(ring, fill=(65,115,132),width=max(1,int(2*scale)))
        if kind == "thrust":
            phase = (t*.9)%1
            for d in (0,.4):
                z = .1-((phase+d)%1)*.75
                arrow(draw,camera.project((x,y,z)),camera.project((x,y,z-.28)),(50,169,199),max(2,int(4*scale)))
    if kind in {"thrust","balance","tilt"}:
        origin = transform((0,0,.3),tilt,elevation)
        top = transform((0,0,1.65 if kind != "balance" else 1.4-.15*math.sin(t*.65)),tilt,elevation)
        arrow(draw,camera.project(origin),camera.project(top),(71,224,184),max(3,int(7*scale)))
        if kind == "balance":
            arrow(draw,camera.project((0,0,elevation-.2)),camera.project((0,0,elevation-1.1)),(250,151,105),max(3,int(7*scale)))
    margin = int(width*.075)
    eyebrow = font(int(25*scale),True)
    title_face = font(int((57 if portrait else 52)*scale),True)
    draw.text((margin,int(height*.075)),"HOW IT WORKS  /  DRONES",font=eyebrow,fill="#57d9c1")
    lines = wrap_text(draw,scene["heading"],title_face,width-margin*2)
    y = int(height*.115)
    for line in lines:
        draw.text((margin,y),line,font=title_face,fill="#f1f7ff")
        y += int(title_face.size*1.25)
    note_face = font(int(27*scale),True)
    if kind == "inside":
        for point,label in [((0,0,.08+.65),"AIRFRAME"),((0,0,.1),"FLIGHT CONTROLLER"),((0,0,-.55),"BATTERY")]:
            start = camera.project(point)
            end = (width*.73,start[1]-height*.025)
            draw.line((start,end),fill="#62dcc8",width=max(2,int(2*scale)))
            label_lines = wrap_text(draw,label,note_face,width*.22)
            for n,line in enumerate(label_lines):
                draw.text((end[0],end[1]+n*note_face.size*1.15),line,font=note_face,fill="#c9f5ec")
    elif kind == "feedback":
        labels = ["SENSE", "COMPARE", "CORRECT"]
        cy = int(height*.73)
        for n,label in enumerate(labels):
            cx = int(width*(.18+n*.32))
            active = int(t*1.1)%3 == n
            color = "#57d9c1" if active else "#344a60"
            draw.rounded_rectangle((cx-width*.13,cy-25*scale,cx+width*.13,cy+35*scale),radius=12,fill=color)
            draw.text((cx,cy+5*scale),label,font=font(int(26*scale),True),fill="#0b1b29" if active else "#dae7f2",anchor="mm")
    else:
        note = {"reveal":"A small adjustment. A stable flight.", "thrust":"AIR DOWN  /  THRUST UP", "balance":"THRUST UP  /  WEIGHT DOWN", "tilt":"ONE FORCE. TWO DIRECTIONS."}[kind]
        draw.text((width*.5,height*.74),note,font=note_face,fill="#9fb8ce",anchor="mm")
    # Safe space below this line is reserved for captions and platform controls.
    by = int(height*.82)
    draw.line((margin,by,width-margin,by),fill="#223b4e",width=2)
    draw.line((margin,by,margin+(width-2*margin)*min(1,t/duration),by),fill="#57d9c1",width=3)
    draw.text((margin,by+15*scale),"ORIGINAL ANIMATION  |  SIMPLIFIED FOR EXPLANATION",font=font(int(18*scale)),fill="#7995ab")
    return image


def render_scene(scene, target, size, cancel, progress=None):
    """Stream frames directly into FFmpeg; never retain a whole animation in memory."""
    width,height = size
    duration = scene["duration"]
    count = math.ceil(duration*30)
    args = [imageio_ffmpeg.get_ffmpeg_exe(),"-y","-hide_banner","-loglevel","error","-f","rawvideo",
            "-pix_fmt","rgb24","-s",f"{width}x{height}","-r","30","-i","pipe:0","-an",
            "-c:v","libx264","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-threads","2",str(target)]
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=errors,
                                   creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
        try:
            for index in range(count):
                if cancel.is_set():
                    raise Cancelled("Animation cancelled")
                process.stdin.write(frame(scene,index/30,duration,size).tobytes())
                if progress and index%90 == 0:
                    progress(index/count)
            process.stdin.close()
            process.wait(timeout=90)
            if process.returncode:
                raise RuntimeError("Animation encoder failed")
        except BrokenPipeError as error:
            errors.seek(0)
            raise RuntimeError(errors.read().decode(errors="replace")[-2000:]) from error
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
    return Path(target)
