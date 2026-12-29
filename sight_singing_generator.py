"""
AP Music Theory Sight Singing Generator Module
Generates 366-day progressive sight singing exercise pairs (Major & Minor)
adhering to AP Music Theory melodic voice-leading and cadential rules.
"""

import random
import os
import subprocess
import xml.etree.ElementTree as ET
from PIL import Image, ImageOps
import music21
import runtime_env

# Key profiles: (Key Name, fifths, comfortable tonic octave for treble clef)
# In Bass Clef, octave is transposed by -1 (e.g. 4 -> 3)
MAJOR_KEYS = [
    ('C', 0, 4),
    ('G', 1, 4),
    ('F', -1, 4),
    ('D', 2, 4),
    ('B-', -2, 4),
    ('A', 3, 4),
    ('E-', -3, 4),
    ('E', 4, 4),
    ('A-', -4, 4),
    # Crazy keys (5, 6, 7 accidentals)
    ('B', 5, 4),
    ('D-', -5, 4),
    ('F#', 6, 4),
    ('G-', -6, 4),
    ('C#', 7, 4),
    ('C-', -7, 4),
]

MINOR_KEYS = [
    ('A', 0, 4),
    ('D', -1, 4),
    ('E', 1, 4),
    ('G', -2, 4),
    ('B', 2, 4),
    ('C', -3, 4),
    ('F#', 3, 4),
    ('F', -4, 4),
    ('C#', 4, 4),
    # Crazy keys (5, 6, 7 accidentals)
    ('G#', 5, 4),
    ('B-', -5, 4),
    ('D#', 6, 4),
    ('E-', -6, 4),
    ('A#', 7, 4),
    ('A-', -7, 4),
]

def get_progress_ratio(day_num, total_days=366):
    """Calculates normalized progress ratio in [0.0, 1.0] across the total series length."""
    if total_days <= 1:
        return 1.0
    ratio = (day_num - 1) / (total_days - 1)
    return max(0.0, min(1.0, ratio))

def get_key_for_day(day_num, mode='major', total_days=366):
    """Progressive key selection scaled dynamically to reach crazy keys (7 accidentals) at the end."""
    key_pool = MAJOR_KEYS if mode == 'major' else MINOR_KEYS
    r = get_progress_ratio(day_num, total_days)
    if r <= 0.16:
        allowed = key_pool[:3]   # 0 to 1 accidental (C, G, F / A, D, E)
    elif r <= 0.40:
        allowed = key_pool[:5]   # up to 2 accidentals (add D, Bb / B, G)
    elif r <= 0.65:
        allowed = key_pool[:7]   # up to 3 accidentals (add A, Eb / F#, C)
    elif r <= 0.80:
        allowed = key_pool[:9]   # up to 4 accidentals (add E, Ab / F, C#)
    else:
        # AP Exam Simulation: full crazy keys (up to 7 accidentals!)
        allowed = key_pool
    return random.choice(allowed)

def get_meter_for_day(day_num, total_days=366):
    """Progressive meter selection scaled dynamically to include compound meter in the later third."""
    r = get_progress_ratio(day_num, total_days)
    if r <= 0.33:
        return random.choice(['4/4', '3/4'])
    elif r <= 0.60:
        return random.choice(['4/4', '3/4', '2/4'])
    else:
        # Later third: include compound meter (6/8)
        return random.choice(['4/4', '3/4', '2/4', '6/8'])

def get_clef_for_day():
    """Randomly selects between Treble and Bass clefs."""
    return random.choice(['treble', 'bass'])

def generate_rhythm_for_measure(meter_str, is_last_measure=False, day_num=1, total_days=366):
    """
    Returns a list of note durations (quarterLengths) for a single measure.
    Progresses from simple values to dotted rhythms and compound subdivisions.
    """
    r = get_progress_ratio(day_num, total_days)
    if meter_str == '4/4':
        if is_last_measure:
            return [4.0]
        if r <= 0.25:
            patterns = [
                [2.0, 2.0],
                [1.0, 1.0, 2.0],
                [2.0, 1.0, 1.0],
                [1.0, 1.0, 1.0, 1.0]
            ]
        elif r <= 0.50:
            patterns = [
                [1.0, 1.0, 2.0],
                [2.0, 1.0, 1.0],
                [1.0, 1.0, 1.0, 1.0],
                [1.5, 0.5, 2.0],           # Dotted quarter + eighth
                [1.0, 1.0, 0.5, 0.5, 1.0],
                [0.5, 0.5, 1.0, 2.0]
            ]
        else:
            patterns = [
                [1.0, 1.0, 2.0],
                [1.5, 0.5, 2.0],
                [1.0, 1.5, 0.5, 1.0],
                [1.0, 0.5, 0.5, 1.0, 1.0],
                [1.5, 0.5, 1.0, 1.0],
                [2.0, 1.5, 0.5],
                [0.5, 0.5, 0.5, 0.5, 2.0]
            ]
    elif meter_str == '3/4':
        if is_last_measure:
            return [3.0]
        if r <= 0.25:
            patterns = [
                [1.0, 1.0, 1.0],
                [2.0, 1.0],
                [1.0, 2.0]
            ]
        elif r <= 0.50:
            patterns = [
                [1.0, 1.0, 1.0],
                [2.0, 1.0],
                [1.0, 2.0],
                [1.5, 0.5, 1.0],
                [1.0, 0.5, 0.5, 1.0]
            ]
        else:
            patterns = [
                [1.0, 1.0, 1.0],
                [2.0, 1.0],
                [1.5, 0.5, 1.0],
                [1.0, 1.5, 0.5],
                [0.5, 0.5, 1.0, 1.0],
                [1.0, 0.5, 0.5, 0.5, 0.5]
            ]
    elif meter_str == '2/4':
        if is_last_measure:
            return [2.0]
        if r <= 0.50:
            patterns = [
                [1.0, 1.0],
                [0.5, 0.5, 1.0],
                [1.0, 0.5, 0.5]
            ]
        else:
            patterns = [
                [1.0, 1.0],
                [1.5, 0.5],
                [0.5, 0.5, 1.0],
                [1.0, 0.5, 0.5],
                [0.5, 0.5, 0.5, 0.5]
            ]
    elif meter_str == '6/8':
        if is_last_measure:
            return [3.0] # Dotted half note
        patterns = [
            [1.5, 1.5],                  # Dotted quarter + dotted quarter
            [1.0, 0.5, 1.5],             # Quarter + eighth + dotted quarter
            [1.5, 1.0, 0.5],             # Dotted quarter + quarter + eighth
            [0.5, 0.5, 0.5, 1.5],        # 3 eighths + dotted quarter
            [1.5, 0.5, 0.5, 0.5],        # Dotted quarter + 3 eighths
            [1.0, 0.5, 1.0, 0.5]         # (Quarter-eighth) * 2
        ]
    return random.choice(patterns)

def generate_melody_degrees(day_num, mode='major', total_days=366):
    """
    Constructs a 4-measure melody scale-degree sequence adhering to AP voice-leading,
    scaled dynamically across total_days.
    Scale degrees:
      1: Tonic (Do)
      2: Re
      3: Mi / Me
      4: Fa
      4.5: Secondary leading tone to Sol (Fi -> Sol)
      5: Sol
      6: La / Le
      7: Ti / Te (raised ONLY when ascending in melodic minor!)
      8: High Do
      0: Low Ti (-1 scale step below 1)
     -1: Low La (-2 scale steps below 1)
     -2: Low Sol (-3 scale steps below 1)
    """
    r = get_progress_ratio(day_num, total_days)
    meter = get_meter_for_day(day_num, total_days)
    
    # Plagal cadence allowed in later third (r >= 0.65) in ~20% of exercises
    use_plagal = (r >= 0.65 and random.random() < 0.20)
    
    # Secondary chromatic accidental in minor AP exam simulation (r >= 0.74)
    allow_secondary = (mode == 'minor' and r >= 0.74 and random.random() < 0.65)
    has_secondary = False
    
    # Rhythms
    m1_rhythms = generate_rhythm_for_measure(meter, False, day_num, total_days)
    m2_rhythms = generate_rhythm_for_measure(meter, False, day_num, total_days)
    m3_rhythms = generate_rhythm_for_measure(meter, False, day_num, total_days)
    m4_rhythms = generate_rhythm_for_measure(meter, True, day_num, total_days)
    
    # Max leap allowed based on dynamic progress ratio
    if r <= 0.25:
        max_step_dist = 1   # Purely stepwise (+-1 step)
    elif r <= 0.50:
        max_step_dist = 2   # 3rds allowed (+-2 steps)
    elif r <= 0.75:
        max_step_dist = 4   # 4ths and 5ths allowed (+-4 steps)
    else:
        max_step_dist = 7   # 6ths and octaves allowed
        
    melody_measures = []
    last_leap_dir = 0
    
    # Measure 1: ALWAYS starts on DO (1)
    current_deg = 1
    m1_degrees = [current_deg]
    
    for _ in range(1, len(m1_rhythms)):
        step_choices = [-1, 1]
        if last_leap_dir != 0:
            # Voice-leading recovery rule: resolve leap in opposite direction by step!
            step_choices = [-last_leap_dir]
            last_leap_dir = 0
        elif max_step_dist >= 2 and current_deg in [1, 3, 5]:
            # Tonic arpeggiation leap
            step_choices.extend([2, -2])
            
        step = random.choice(step_choices)
        cand = current_deg + step
        if abs(step) >= 3:
            last_leap_dir = 1 if step > 0 else -1
        else:
            last_leap_dir = 0
            
        if -2 <= cand <= 6:
            current_deg = cand
        m1_degrees.append(current_deg)
    melody_measures.append((m1_rhythms, m1_degrees))
    
    # Measure 2: Predominant or continuation
    m2_degrees = []
    for _ in range(len(m2_rhythms)):
        step_choices = [-1, 1]
        if last_leap_dir != 0:
            step_choices = [-last_leap_dir]
            last_leap_dir = 0
        else:
            if max_step_dist >= 2:
                step_choices.extend([2, -2])
            if max_step_dist >= 4 and random.random() < 0.25:
                step_choices.extend([3, -3, 4, -4])
            if max_step_dist >= 7 and random.random() < 0.15:
                step_choices.extend([5, -5, 7, -7])
                
        step = random.choice(step_choices)
        cand = current_deg + step
        if abs(step) >= 3:
            last_leap_dir = 1 if step > 0 else -1
        else:
            last_leap_dir = 0
            
        if -2 <= cand <= 8:
            current_deg = cand
        m2_degrees.append(current_deg)
        
    # If secondary accidental allowed, place half-step secondary leading tone (4.5 -> 5) in measure 2
    if allow_secondary and len(m2_degrees) >= 2:
        if len(m2_degrees) >= 3 and m2_degrees[-3] == 4:
            m2_degrees[-3] = 3
        m2_degrees[-2] = 4.5
        m2_degrees[-1] = 5
        current_deg = 5
        has_secondary = True
        
    melody_measures.append((m2_rhythms, m2_degrees))
    
    # Measure 3: Dominant function leading into Cadence
    m3_degrees = []
    for i in range(len(m3_rhythms)):
        if i == len(m3_rhythms) - 1:
            # Penultimate note! Must be an AP cadential approach tone
            if use_plagal:
                cand = 4 # Fa -> Do
            else:
                # Ti -> Do (0 or 7), Re -> Do (2), or So -> Do (-2 or 5)
                cadence_candidates = [0, 2, 5, -2, 7]
                valid_candidates = [c for c in cadence_candidates if c != current_deg]
                if not valid_candidates:
                    valid_candidates = cadence_candidates
                valid_candidates.sort(key=lambda x: abs(x - current_deg))
                cand = valid_candidates[0]
            current_deg = cand
            last_leap_dir = 0
            m3_degrees.append(current_deg)
        else:
            step_choices = [-1, 1]
            if last_leap_dir != 0:
                step_choices = [-last_leap_dir]
                last_leap_dir = 0
            elif max_step_dist >= 2:
                step_choices.extend([2, -2])
                
            step = random.choice(step_choices)
            cand = current_deg + step
            if abs(step) >= 3:
                last_leap_dir = 1 if step > 0 else -1
            else:
                last_leap_dir = 0
                
            if -2 <= cand <= 8:
                current_deg = cand
            m3_degrees.append(current_deg)
    melody_measures.append((m3_rhythms, m3_degrees))
    
    # Measure 4: ALWAYS resolves to DO on downbeat!
    # If approaching from upper leading tone (7), resolve upward to high Do (8)
    final_deg = 8 if current_deg >= 7 else 1
    m4_degrees = [final_deg]
    melody_measures.append((m4_rhythms, m4_degrees))
    
    return meter, melody_measures, use_plagal, has_secondary

def degree_to_pitch_with_context(deg_or_idx, next_or_degrees, key_name, mode, tonic_octave):
    """
    Converts a scale degree (-2 to 8) to a concrete music21 Pitch with context:
    - In minor keys:
      * Degree 7 is raised ONLY when ascending (followed by Do or chord tone),
        and stays UNRAISED (natural minor / subtonic) when descending.
      * Degree 6 is raised ONLY when ascending to raised 7th (melodic minor).
      * Degree 4.5 is the chromatic secondary leading tone to Sol (Fi -> Sol).
      * Repeated degrees are evaluated with full forward lookahead so that consecutive
        tones never produce cross-relations or ungrammatical chromatic steps (e.g. La-Te-Ti-Do).
    """
    if isinstance(next_or_degrees, (list, tuple)):
        all_degrees = next_or_degrees
        idx = deg_or_idx
        deg = all_degrees[idx]
    else:
        deg = deg_or_idx
        idx = 0
        all_degrees = [deg]
        if next_or_degrees is not None:
            all_degrees.append(next_or_degrees)

    k = music21.key.Key(key_name, mode)
    tonic = music21.pitch.Pitch(f"{key_name}{tonic_octave}")
    scale = k.getScale(mode)
    
    # Secondary chromatic accidental: half step below scale degree 5 (Fi -> Sol)
    if deg == 4.5:
        curr = tonic
        for _ in range(4):
            curr = scale.next(curr, direction=music21.scale.Direction.ASCENDING)
        # One half-step below 5
        return curr.transpose('-m2')

    if deg == 1:
        return tonic
    elif deg > 1:
        curr = tonic
        for _ in range(int(deg) - 1):
            curr = scale.next(curr, direction=music21.scale.Direction.ASCENDING)
            
        if mode == 'minor':
            if deg == 7:
                # Look ahead past any repeated 7s to check true direction
                next_non_7 = None
                for d in all_degrees[idx + 1:]:
                    if d != 7:
                        next_non_7 = d
                        break
                # Leading tone ONLY when ascending (followed by Do or upper chord tones), NOT when descending!
                is_ascending = (next_non_7 in [1, 8, 2, 3] or next_non_7 is None)
                if is_ascending:
                    curr = tonic.transpose('P8').transpose('-m2')
            elif deg == 6:
                # Look ahead past repeated 6s to find target
                next_non_6 = None
                next_non_6_idx = None
                for j, d in enumerate(all_degrees[idx + 1:], start=idx + 1):
                    if d != 6:
                        next_non_6 = d
                        next_non_6_idx = j
                        break
                # Melodic minor raised 6th ONLY if ascending into raised 7th that resolves upward!
                is_7_ascending = False
                if next_non_6 == 7:
                    next_non_7 = None
                    for d in all_degrees[next_non_6_idx + 1:]:
                        if d != 7:
                            next_non_7 = d
                            break
                    if next_non_7 in [1, 8, 2, 3] or next_non_7 is None:
                        is_7_ascending = True
                if is_7_ascending:
                    curr = tonic.transpose('M6')
        return curr
    else: # deg <= 0 (0 is low 7, -1 is low 6, -2 is low 5)
        curr = tonic
        steps_down = 1 - int(deg)
        for _ in range(steps_down):
            curr = scale.next(curr, direction=music21.scale.Direction.DESCENDING)
        if mode == 'minor':
            if deg == 0:
                next_non_0 = None
                for d in all_degrees[idx + 1:]:
                    if d != 0:
                        next_non_0 = d
                        break
                is_ascending = (next_non_0 in [1, 2, 8] or next_non_0 is None)
                if is_ascending:
                    curr = tonic.transpose('-m2')
            elif deg == -1:
                next_non_neg1 = None
                next_non_neg1_idx = None
                for j, d in enumerate(all_degrees[idx + 1:], start=idx + 1):
                    if d != -1:
                        next_non_neg1 = d
                        next_non_neg1_idx = j
                        break
                is_0_ascending = False
                if next_non_neg1 == 0:
                    next_non_0 = None
                    for d in all_degrees[next_non_neg1_idx + 1:]:
                        if d != 0:
                            next_non_0 = d
                            break
                    if next_non_0 in [1, 2, 8] or next_non_0 is None:
                        is_0_ascending = True
                if is_0_ascending:
                    curr = tonic.transpose('-m3')
        return curr

def build_score(day_num, mode='major', clef_name=None, total_days=366):
    """
    Builds a complete music21 Score object for the given day and mode, scaled to total_days.
    Randomly chooses Treble or Bass clef if not provided, adjusting vocal octave registration.
    """
    if clef_name is None:
        clef_name = get_clef_for_day()
        
    key_name, fifths, tonic_oct = get_key_for_day(day_num, mode, total_days)
    # Bass clef registration: shift tonic down 1 octave to sit cleanly on bass staff (C3 - F4)
    if clef_name == 'bass':
        tonic_oct = tonic_oct - 1
        
    meter, measure_data, is_plagal, has_secondary = generate_melody_degrees(day_num, mode, total_days)
    
    # Flatten degrees to provide forward context (next note) for melodic minor & chromatic inflection
    all_degrees = []
    for rhythms, degrees in measure_data:
        all_degrees.extend(degrees)
        
    score = music21.stream.Score()
    part = music21.stream.Part()
    
    note_counter = 0
    for m_idx, (rhythms, degrees) in enumerate(measure_data):
        m = music21.stream.Measure(number=m_idx + 1)
        if m_idx == 0:
            m.keySignature = music21.key.KeySignature(fifths)
            m.timeSignature = music21.meter.TimeSignature(meter)
            if clef_name == 'bass':
                m.clef = music21.clef.BassClef()
            else:
                m.clef = music21.clef.TrebleClef()
            
            # Explicit performance tempo strictly between 60-90 BPM
            if meter == '6/8':
                tempo_bpm = random.choice([66, 68, 72, 76, 80])
                m.append(music21.tempo.MetronomeMark(number=tempo_bpm, referent=music21.note.Note(type='quarter', dots=1)))
            else:
                tempo_bpm = random.choice([66, 70, 72, 76, 80, 84])
                m.append(music21.tempo.MetronomeMark(number=tempo_bpm, referent=music21.note.Note(type='quarter')))
            
        for dur, deg in zip(rhythms, degrees):
            p = degree_to_pitch_with_context(note_counter, all_degrees, key_name, mode, tonic_oct)
            n = music21.note.Note(p, quarterLength=dur)
            m.append(n)
            note_counter += 1
            
        if m_idx == len(measure_data) - 1:
            m.rightBarline = music21.bar.Barline('final')
            
        part.append(m)
        
    score.append(part)
    return score, key_name, meter, is_plagal, clef_name, has_secondary

def crop_image_whitespace(img_path, margin=20):
    """
    Crops whitespace around notation staves using alpha transparency detection
    or fallback grayscale pixel inversion.
    """
    try:
        img = Image.open(img_path)
        bbox = None
        
        # Check alpha channel if available
        if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info):
            alpha = img.split()[-1]
            alpha_bbox = alpha.getbbox()
            # Only use alpha bbox if it's smaller than full page
            if alpha_bbox and (alpha_bbox[2] - alpha_bbox[0] < img.width or alpha_bbox[3] - alpha_bbox[1] < img.height):
                bbox = alpha_bbox
                
        if not bbox:
            gray = img.convert('L')
            inv = ImageOps.invert(gray)
            bbox = inv.getbbox()
            
        if bbox:
            l = max(0, bbox[0] - margin)
            t = max(0, bbox[1] - margin)
            r = min(img.width, bbox[2] + margin)
            b = min(img.height, bbox[3] + margin)
            cropped = img.crop((l, t, r, b))
            cropped.save(img_path)
            return True
    except Exception as e:
        print(f"Failed to crop {os.path.basename(img_path)}: {e}")
    return False

def generate_and_export_exercise(day_num, mode, output_dir, mscore_path=None, total_days=366):
    """
    Generates a single exercise, writes .musicxml, strips metadata & page breaks,
    renders PNG via MuseScore, and crops to stave dimensions.
    Returns (xml_path, png_path, info_dict).
    """
    if mscore_path is None:
        mscore_path = runtime_env.get_musescore_bin()
    os.makedirs(output_dir, exist_ok=True)
    pad_len = max(3, len(str(total_days)))
    base_name = f"Day {day_num:0{pad_len}d} {mode.capitalize()}"
    xml_path = os.path.join(output_dir, f"{base_name}.musicxml")
    png_final_path = os.path.join(output_dir, f"{base_name}.png")
    
    score, key_name, meter, is_plagal, clef_name, has_secondary = build_score(day_num, mode, total_days=total_days)
    score.write('musicxml', fp=xml_path)
    
    # Prune XML metadata and forced page breaks so MuseScore renders directly on Page 1
    tree = ET.parse(xml_path)
    root = tree.getroot()
    for tag in ['work', 'identification', 'movement-title']:
        el = root.find(tag)
        if el is not None: root.remove(el)
    for credit in root.findall('credit'):
        root.remove(credit)
    for print_el in root.findall('.//print'):
        if 'new-page' in print_el.attrib:
            del print_el.attrib['new-page']
    tree.write(xml_path)
    
    # Render PNG using MuseScore CLI
    if mscore_path and os.path.exists(mscore_path):
        temp_png_base = os.path.join(output_dir, f"temp_{base_name}.png")
        cmd = [mscore_path, xml_path, "-o", temp_png_base]
        runtime_env.run_hidden(cmd)
        
        # Check output variants
        rendered = temp_png_base.replace(".png", "-1.png")
        if not os.path.exists(rendered) and os.path.exists(temp_png_base):
            rendered = temp_png_base
            
        if os.path.exists(rendered):
            # Crop margins cleanly
            crop_image_whitespace(rendered, margin=20)
            if os.path.exists(png_final_path):
                os.remove(png_final_path)
            os.rename(rendered, png_final_path)
            
            # Clean up any leftover temp files
            if os.path.exists(temp_png_base):
                os.remove(temp_png_base)
        else:
            print(f"Warning: MuseScore output not found for {base_name}")
            
    info = {
        'day': day_num,
        'total_days': total_days,
        'ratio': get_progress_ratio(day_num, total_days),
        'mode': mode,
        'key': key_name,
        'meter': meter,
        'clef': clef_name,
        'plagal': is_plagal,
        'secondary': has_secondary,
        'xml': xml_path,
        'png': png_final_path
    }
    return xml_path, png_final_path, info
