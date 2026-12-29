"""
melodic_dictation_generator.py

Melodic Dictation Series Generator & Video Producer for AP Music Theory.
Generates:
1. Full Answer Sheet (.png & .musicxml)
2. Student Blank Worksheet (.png) with Clef, Key Signature, Time Signature, and First Note given
3. High-quality 0dB peak-normalized Audio (.mp3)
4. Class Rehearsal Video (.mp4) with 3 playings, two 30-second live countdown pauses, and a 2-minute answer reveal.
"""

import os
import re
import time
import shutil
import tempfile
import subprocess
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw, ImageFont, ImageOps

import sight_singing_generator as ssg

MUSESCORE_BIN = "/Applications/MuseScore 4.app/Contents/MacOS/mscore"

def generate_student_worksheet_from_xml(src_xml_path, out_xml_path, out_png_path):
    """
    Parses full exercise MusicXML, keeps ONLY key, meter, clef, and the very first note.
    Removes subsequent notes so measures become blank staves with barlines.
    Renders to PNG via MuseScore and crops margins.
    """
    tree = ET.parse(src_xml_path)
    root = tree.getroot()

    # Strip metadata and page headers
    for tag in ['work', 'identification', 'movement-title']:
        el = root.find(tag)
        if el is not None:
            root.remove(el)
    for credit in root.findall('credit'):
        root.remove(credit)
    for print_el in root.findall('.//print'):
        if 'new-page' in print_el.attrib:
            del print_el.attrib['new-page']

    part = root.find('part')
    if part is not None:
        measures = part.findall('measure')
        first_note_kept = False
        for m in measures:
            for n in list(m.findall('note')):
                if not first_note_kept and n.find('pitch') is not None:
                    first_note_kept = True
                else:
                    # Turn subsequent notes into invisible rests preserving duration
                    # so that Measure 1 and all other measures maintain full, spacious width
                    pitch_el = n.find('pitch')
                    if pitch_el is not None:
                        n.remove(pitch_el)
                    if n.find('rest') is None:
                        rest_el = ET.Element('rest')
                        n.insert(0, rest_el)
                    n.set('print-object', 'no')
                    for child_tag in ['lyric', 'accidental', 'notations', 'beam', 'stem']:
                        child = n.find(child_tag)
                        if child is not None:
                            n.remove(child)

    os.makedirs(os.path.dirname(out_xml_path), exist_ok=True)
    tree.write(out_xml_path)

    # Render PNG with MuseScore
    temp_dir = tempfile.mkdtemp(prefix="mscore_student_")
    try:
        temp_png_base = os.path.join(temp_dir, "student_render.png")
        cmd = [MUSESCORE_BIN, out_xml_path, "-o", temp_png_base]
        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        rendered_png = temp_png_base.replace(".png", "-1.png")
        if not os.path.exists(rendered_png):
            if os.path.exists(temp_png_base):
                rendered_png = temp_png_base
            else:
                files = os.listdir(temp_dir)
                found = [f for f in files if f.startswith("student_render") and f.endswith(".png")]
                if found:
                    rendered_png = os.path.join(temp_dir, sorted(found)[0])

        if os.path.exists(rendered_png):
            shutil.copy(rendered_png, out_png_path)
            ssg.crop_image_whitespace(out_png_path, margin=20)
        else:
            raise RuntimeError(f"MuseScore failed to render student worksheet for {src_xml_path}")
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    return out_png_path

def generate_dictation_audio(xml_path, out_mp3_path, normalize_db=0.0):
    """
    Renders MusicXML to MP3 via MuseScore 4 and peak normalizes to target dB (default 0.0dB).
    """
    os.makedirs(os.path.dirname(out_mp3_path), exist_ok=True)
    temp_dir = tempfile.mkdtemp(prefix="audio_render_")
    try:
        raw_mp3 = os.path.join(temp_dir, "raw.mp3")
        cmd = [MUSESCORE_BIN, xml_path, "-o", raw_mp3]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if not os.path.exists(raw_mp3) or os.path.getsize(raw_mp3) == 0:
            raise RuntimeError(f"MuseScore audio export failed: {res.stderr.decode()}")

        # Detect peak audio volume
        cmd_detect = ["ffmpeg", "-i", raw_mp3, "-filter:a", "volumedetect", "-f", "null", "/dev/null"]
        res_detect = subprocess.run(cmd_detect, stderr=subprocess.PIPE, stdout=subprocess.PIPE)
        output = res_detect.stderr.decode()

        match = re.search(r"max_volume:\s+(-?\d+\.\d+)\s+dB", output)
        if match:
            max_vol = float(match.group(1))
            diff = normalize_db - max_vol
            if diff > 0.1:
                cmd_norm = ["ffmpeg", "-y", "-i", raw_mp3, "-filter:a", f"volume={diff:.1f}dB", out_mp3_path]
                subprocess.run(cmd_norm, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            else:
                shutil.copy(raw_mp3, out_mp3_path)
        else:
            shutil.copy(raw_mp3, out_mp3_path)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    return out_mp3_path

def create_dictation_slide(title, subtitle, notation_png_path, out_slide_path, is_answer=False):
    """
    Creates a 1280x720 video slide with dark background and centered white music card.
    """
    W, H = 1280, 720
    bg_color = (15, 23, 42)    # Slate 900
    card_bg = (255, 255, 255)  # Crisp white card for music legibility

    img = Image.new('RGB', (W, H), color=bg_color)
    draw = ImageDraw.Draw(img)

    try:
        font_title = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 36)
        font_sub = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 24)
    except IOError:
        font_title = font_sub = ImageFont.load_default()

    draw.text((60, 42), title, fill=(248, 250, 252), font=font_title)
    sub_color = (52, 211, 153) if is_answer else (56, 189, 248)
    draw.text((60, 92), subtitle, fill=sub_color, font=font_sub)

    card_x1, card_y1 = 50, 150
    card_x2, card_y2 = W - 50, H - 60
    card_w = card_x2 - card_x1
    card_h = card_y2 - card_y1

    draw.rounded_rectangle([card_x1, card_y1, card_x2, card_y2], radius=12, fill=card_bg, outline=(51, 65, 85), width=2)

    if os.path.exists(notation_png_path):
        not_img = Image.open(notation_png_path)
        max_nw = card_w - 40
        max_nh = card_h - 40
        ratio = min(max_nw / max(1, not_img.width), max_nh / max(1, not_img.height))
        new_w = max(1, int(not_img.width * ratio))
        new_h = max(1, int(not_img.height * ratio))
        not_resized = not_img.resize((new_w, new_h), Image.Resampling.LANCZOS)

        paste_x = card_x1 + (card_w - new_w) // 2
        paste_y = card_y1 + (card_h - new_h) // 2
        img.paste(not_resized, (paste_x, paste_y), mask=not_resized if not_resized.mode == 'RGBA' else None)

    os.makedirs(os.path.dirname(out_slide_path), exist_ok=True)
    img.save(out_slide_path)
    return out_slide_path

def generate_rehearsal_video(base_title, student_png, answer_png, norm_mp3, out_mp4_path,
                             pause1_dur=30, pause2_dur=30, ans_dur=120,
                             is_cancelled_callback=None, progress_callback=None):
    """
    Compiles full rehearsal video (.mp4):
    - Play 1 with Student Excerpt + Normalized Audio
    - Pause 1 with 30s countdown + Student Excerpt
    - Play 2 with Student Excerpt + Normalized Audio
    - Pause 2 with 30s countdown + Student Excerpt
    - Play 3 with Student Excerpt + Normalized Audio
    - Answer Reveal with Full Solution for 120s (2 minutes)
    """
    os.makedirs(os.path.dirname(out_mp4_path), exist_ok=True)
    temp_dir = tempfile.mkdtemp(prefix="dictation_vid_")
    try:
        def check_cancelled():
            if is_cancelled_callback and is_cancelled_callback():
                raise InterruptedError("Video generation cancelled by user.")

        def update_progress(desc):
            if progress_callback:
                progress_callback(desc)

        W, H = 1280, 720
        bg_color = (15, 23, 42)
        card_bg = (255, 255, 255)

        try:
            font_title = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 36)
            font_sub = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 24)
        except IOError:
            font_title = font_sub = ImageFont.load_default()

        # Cache template base slides
        def make_base_slide(notation_path):
            img = Image.new('RGB', (W, H), color=bg_color)
            draw = ImageDraw.Draw(img)
            card_x1, card_y1, card_x2, card_y2 = 50, 150, W - 50, H - 60
            card_w, card_h = card_x2 - card_x1, card_y2 - card_y1
            draw.rounded_rectangle([card_x1, card_y1, card_x2, card_y2], radius=12, fill=card_bg, outline=(51, 65, 85), width=2)
            if os.path.exists(notation_path):
                not_img = Image.open(notation_path)
                ratio = min((card_w - 40) / max(1, not_img.width), (card_h - 40) / max(1, not_img.height))
                new_w = max(1, int(not_img.width * ratio))
                new_h = max(1, int(not_img.height * ratio))
                not_resized = not_img.resize((new_w, new_h), Image.Resampling.LANCZOS)
                paste_x = card_x1 + (card_w - new_w) // 2
                paste_y = card_y1 + (card_h - new_h) // 2
                img.paste(not_resized, (paste_x, paste_y), mask=not_resized if not_resized.mode == 'RGBA' else None)
            return img

        student_base = make_base_slide(student_png)
        answer_base = make_base_slide(answer_png)

        # 1. Play Segment helper
        def compile_play_seg(seg_num, word, out_path):
            check_cancelled()
            slide = student_base.copy()
            draw = ImageDraw.Draw(slide)
            draw.text((60, 42), base_title, fill=(248, 250, 252), font=font_title)
            draw.text((60, 92), f"{word} Playing ({seg_num} of 3) • Listen carefully", fill=(56, 189, 248), font=font_sub)
            slide_p = os.path.join(temp_dir, f"play_{seg_num}.png")
            slide.save(slide_p)

            cmd = [
                "ffmpeg", "-y", "-loop", "1", "-i", slide_p,
                "-i", norm_mp3,
                "-c:v", "libx264", "-c:a", "aac", "-b:v", "150k", "-r", "5",
                "-pix_fmt", "yuv420p", "-shortest",
                out_path
            ]
            subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        # 2. Pause Segment helper with countdown
        def compile_pause_seg(seg_num, duration, out_path):
            check_cancelled()
            frames_dir = os.path.join(temp_dir, f"frames_{seg_num}")
            os.makedirs(frames_dir, exist_ok=True)
            for s in range(duration, 0, -1):
                slide = student_base.copy()
                draw = ImageDraw.Draw(slide)
                draw.text((60, 42), base_title, fill=(248, 250, 252), font=font_title)
                draw.text((60, 92), f"Next Playing in: {s:02d}s • Working Time", fill=(251, 191, 36), font=font_sub)
                frame_idx = duration - s + 1
                slide.save(os.path.join(frames_dir, f"frame_{frame_idx:03d}.png"))

            cmd = [
                "ffmpeg", "-y",
                "-r", "1", "-f", "image2", "-i", os.path.join(frames_dir, "frame_%03d.png"),
                "-f", "lavfi", "-i", "anullsrc=r=44100:channel_layout=stereo",
                "-c:v", "libx264", "-c:a", "aac", "-b:v", "150k", "-r", "5",
                "-pix_fmt", "yuv420p", "-t", str(duration),
                out_path
            ]
            subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        # 3. Answer Segment helper (120s)
        def compile_answer_seg(duration, out_path):
            check_cancelled()
            slide = answer_base.copy()
            draw = ImageDraw.Draw(slide)
            draw.text((60, 42), base_title, fill=(248, 250, 252), font=font_title)
            draw.text((60, 92), "Correct Answer Key • Review for 2 Minutes", fill=(52, 211, 153), font=font_sub)
            slide_p = os.path.join(temp_dir, "ans_slide.png")
            slide.save(slide_p)

            cmd = [
                "ffmpeg", "-y",
                "-loop", "1", "-i", slide_p,
                "-f", "lavfi", "-i", "anullsrc=r=44100:channel_layout=stereo",
                "-c:v", "libx264", "-c:a", "aac", "-b:v", "150k", "-r", "5",
                "-pix_fmt", "yuv420p", "-t", str(duration),
                out_path
            ]
            subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        p1 = os.path.join(temp_dir, "p1.mp4")
        pause1 = os.path.join(temp_dir, "pause1.mp4")
        p2 = os.path.join(temp_dir, "p2.mp4")
        pause2 = os.path.join(temp_dir, "pause2.mp4")
        p3 = os.path.join(temp_dir, "p3.mp4")
        ans = os.path.join(temp_dir, "ans.mp4")

        update_progress("Rendering Playback 1...")
        compile_play_seg(1, "First", p1)

        update_progress(f"Rendering {pause1_dur}s Countdown Pause 1...")
        compile_pause_seg(1, pause1_dur, pause1)

        update_progress("Rendering Playback 2...")
        compile_play_seg(2, "Second", p2)

        update_progress(f"Rendering {pause2_dur}s Countdown Pause 2...")
        compile_pause_seg(2, pause2_dur, pause2)

        update_progress("Rendering Playback 3...")
        compile_play_seg(3, "Third", p3)

        update_progress(f"Rendering {ans_dur}s Answer Review Slide...")
        compile_answer_seg(ans_dur, ans)

        # Concatenate segments
        update_progress("Stitching final MP4 rehearsal video...")
        concat_list = os.path.join(temp_dir, "concat.txt")
        with open(concat_list, "w") as f:
            for seg in [p1, pause1, p2, pause2, p3, ans]:
                f.write(f"file '{seg}'\n")

        cmd_concat = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list, "-c", "copy", out_mp4_path]
        res_concat = subprocess.run(cmd_concat, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if res_concat.returncode != 0:
            raise RuntimeError(f"FFmpeg video concatenation failed: {res_concat.stderr.decode()}")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    return out_mp4_path

def generate_and_export_dictation(day_num, mode, output_dir, total_days=366,
                                  gen_student=True, gen_answer=True, gen_audio=True, gen_video=True,
                                  is_cancelled_callback=None, progress_callback=None):
    """
    High-level generator for a single Melodic Dictation day:
    Produces Answer Key, Student Worksheet, 0dB Audio, and Rehearsal Video according to options.
    """
    pad_len = max(3, len(str(total_days)))
    base_name = f"Day_{day_num:0{pad_len}d}_{mode.capitalize()}"
    base_title = f"Melodic Dictation — Day {day_num:0{pad_len}d}/{total_days} ({mode.capitalize()})"

    os.makedirs(output_dir, exist_ok=True)

    # 1. Generate full score (Answer Key)
    ans_xml_path = os.path.join(output_dir, f"{base_name}_Answer.musicxml")
    ans_png_path = os.path.join(output_dir, f"{base_name}_Answer.png")

    # Generate via ssg musical engine
    score, key_name, meter, is_plagal, clef_name, has_secondary = ssg.build_score(day_num, mode, total_days=total_days)
    score.write('musicxml', fp=ans_xml_path)

    # Prune and clean XML for Answer
    tree = ET.parse(ans_xml_path)
    root = tree.getroot()
    for tag in ['work', 'identification', 'movement-title']:
        el = root.find(tag)
        if el is not None:
            root.remove(el)
    for credit in root.findall('credit'):
        root.remove(credit)
    for print_el in root.findall('.//print'):
        if 'new-page' in print_el.attrib:
            del print_el.attrib['new-page']
    tree.write(ans_xml_path)

    # Render Answer PNG
    temp_dir = tempfile.mkdtemp(prefix="ans_png_")
    try:
        temp_png_base = os.path.join(temp_dir, "ans_render.png")
        cmd = [MUSESCORE_BIN, ans_xml_path, "-o", temp_png_base]
        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        rendered_png = temp_png_base.replace(".png", "-1.png")
        if not os.path.exists(rendered_png):
            if os.path.exists(temp_png_base):
                rendered_png = temp_png_base
            else:
                files = os.listdir(temp_dir)
                found = [f for f in files if f.startswith("ans_render") and f.endswith(".png")]
                if found:
                    rendered_png = os.path.join(temp_dir, sorted(found)[0])

        if os.path.exists(rendered_png):
            shutil.copy(rendered_png, ans_png_path)
            ssg.crop_image_whitespace(ans_png_path, margin=20)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    # 2. Student Worksheet
    student_xml_path = os.path.join(output_dir, f"{base_name}_Student.musicxml")
    student_png_path = os.path.join(output_dir, f"{base_name}_Student.png")
    generate_student_worksheet_from_xml(ans_xml_path, student_xml_path, student_png_path)

    # 3. Normalized Audio (MP3)
    norm_mp3_path = os.path.join(output_dir, f"{base_name}.mp3")
    if gen_audio or gen_video:
        generate_dictation_audio(ans_xml_path, norm_mp3_path, normalize_db=0.0)

    # 4. Rehearsal Video (MP4)
    out_mp4_path = os.path.join(output_dir, f"{base_name}.mp4")
    if gen_video:
        generate_rehearsal_video(
            base_title=base_title,
            student_png=student_png_path,
            answer_png=ans_png_path,
            norm_mp3=norm_mp3_path,
            out_mp4_path=out_mp4_path,
            pause1_dur=30,
            pause2_dur=30,
            ans_dur=120,
            is_cancelled_callback=is_cancelled_callback,
            progress_callback=progress_callback
        )

    # Clean up non-requested files if user opted out
    if not gen_student:
        if os.path.exists(student_png_path): os.remove(student_png_path)
        if os.path.exists(student_xml_path): os.remove(student_xml_path)

    if not gen_answer:
        if os.path.exists(ans_png_path): os.remove(ans_png_path)
        if os.path.exists(ans_xml_path): os.remove(ans_xml_path)

    if not gen_audio and not gen_video:
        if os.path.exists(norm_mp3_path): os.remove(norm_mp3_path)

    info = {
        'day': day_num,
        'total_days': total_days,
        'ratio': ssg.get_progress_ratio(day_num, total_days),
        'mode': mode,
        'key': key_name,
        'meter': meter,
        'clef': clef_name,
        'plagal': is_plagal,
        'secondary': has_secondary,
        'ans_png': ans_png_path if os.path.exists(ans_png_path) else None,
        'student_png': student_png_path if os.path.exists(student_png_path) else None,
        'mp3': norm_mp3_path if os.path.exists(norm_mp3_path) else None,
        'mp4': out_mp4_path if os.path.exists(out_mp4_path) else None
    }
    return info
