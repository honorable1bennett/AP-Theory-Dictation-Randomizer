"""
harmonic_dictation_generator.py

Harmonic Dictation Series Generator & Video Producer for AP Music Theory.
Generates:
1. Expected Student Answer (.png) - Soprano and Bass lines only with Roman Numeral Analysis
2. Full Clarification Answer Key (.png & .musicxml) - Complete 4-voice (SATB) texture with Roman numerals
3. Student Blank Worksheet (.png) - Grand staff with first Soprano and Bass notes + starting Roman numeral given, blank measures
4. Peak-Normalized 0dB Audio (.mp3) - Inner voices balanced with lower velocity for realistic dictation feel
5. Class Rehearsal Video (.mp4) - 3 playings, two 30-second countdown pauses, and 2-minute dual answer reveal
"""

import os
import re
import copy
import random
import shutil
import tempfile
import subprocess
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw, ImageFont

import music21
import sight_singing_generator as ssg

MUSESCORE_BIN = "/Applications/MuseScore 4.app/Contents/MacOS/mscore"

# Unicode Roman numeral figure helpers
FIG_MAP = {
    '6': '⁶',
    '64': '⁶₄',
    '7': '⁷',
    '65': '⁶₅',
    '43': '⁴₃',
    '42': '⁴₂',
    '2': '⁴₂',
    'o': '°',
    'o6': '°⁶',
    'o7': '°⁷',
    '/o7': 'ø⁷'
}

def format_roman_display(rn_alone, fig):
    """Formats a Roman numeral and inversion figure with proper superscripts."""
    if not fig or fig == '53' or fig == '':
        return rn_alone
    f_str = FIG_MAP.get(fig, fig)
    return f"{rn_alone}{f_str}"

# Standard AP progression templates across difficulty phases
PROGRESSIONS_MAJOR = {
    'phase1': [
        # Simple 2-voice movements / basic cadences (4 to 5 chords)
        [('I', ''), ('V', ''), ('I', '')],
        [('I', ''), ('IV', ''), ('V', ''), ('I', '')],
        [('I', ''), ('V', ''), ('IV', ''), ('I', '')],
        [('I', ''), ('IV', ''), ('I', ''), ('V', ''), ('I', '')]
    ],
    'phase2': [
        # Adding inner notes, vi and root V7 (5 to 6 chords)
        [('I', ''), ('vi', ''), ('IV', ''), ('V', ''), ('I', '')],
        [('I', ''), ('IV', ''), ('V', '7'), ('I', '')],
        [('I', ''), ('ii', ''), ('V', ''), ('I', '')],
        [('I', ''), ('IV', ''), ('ii', ''), ('V', '7'), ('I', '')],
        [('I', ''), ('V', ''), ('vi', ''), ('IV', ''), ('V', ''), ('I', '')]
    ],
    'phase3': [
        # First inversions, ii6, cadential 6/4, inverted V7 (6 to 7 chords)
        [('I', ''), ('I', '6'), ('IV', ''), ('I', '64'), ('V', ''), ('I', '')],
        [('I', ''), ('V', '6'), ('I', ''), ('IV', ''), ('V', '7'), ('I', '')],
        [('I', ''), ('IV', ''), ('ii', '6'), ('V', ''), ('I', '')],
        [('I', ''), ('I', '6'), ('ii', '6'), ('I', '64'), ('V', '7'), ('I', '')],
        [('I', ''), ('V', '65'), ('I', ''), ('IV', ''), ('V', '7'), ('I', '')]
    ],
    'phase4': [
        # Full AP Exam Simulation (6 to 8 chords with inversions & cadential figures)
        [('I', ''), ('V', '6'), ('I', ''), ('IV', ''), ('I', '64'), ('V', '7'), ('I', '')],
        [('I', ''), ('I', '6'), ('IV', ''), ('ii', '6'), ('I', '64'), ('V', '7'), ('I', '')],
        [('I', ''), ('vi', ''), ('ii', '6'), ('I', '64'), ('V', '7'), ('I', '')],
        [('I', ''), ('V', '65'), ('I', ''), ('ii', '6'), ('V', ''), ('vi', ''), ('V', '7'), ('I', '')],
        [('I', ''), ('IV', ''), ('vii', 'o6'), ('I', '6'), ('ii', '6'), ('V', '7'), ('I', '')],
        [('I', ''), ('V', '42'), ('I', '6'), ('IV', ''), ('I', '64'), ('V', '7'), ('I', '')]
    ]
}

PROGRESSIONS_MINOR = {
    'phase1': [
        [('i', ''), ('V', ''), ('i', '')],
        [('i', ''), ('iv', ''), ('V', ''), ('i', '')],
        [('i', ''), ('V', ''), ('iv', ''), ('i', '')],
        [('i', ''), ('iv', ''), ('i', ''), ('V', ''), ('i', '')]
    ],
    'phase2': [
        [('i', ''), ('VI', ''), ('iv', ''), ('V', ''), ('i', '')],
        [('i', ''), ('iv', ''), ('V', '7'), ('i', '')],
        [('i', ''), ('iv', ''), ('ii', 'o'), ('V', '7'), ('i', '')],
        [('i', ''), ('V', ''), ('VI', ''), ('iv', ''), ('V', ''), ('i', '')]
    ],
    'phase3': [
        [('i', ''), ('i', '6'), ('iv', ''), ('i', '64'), ('V', ''), ('i', '')],
        [('i', ''), ('V', '6'), ('i', ''), ('iv', ''), ('V', '7'), ('i', '')],
        [('i', ''), ('iv', ''), ('ii', 'o6'), ('V', ''), ('i', '')],
        [('i', ''), ('i', '6'), ('ii', 'o6'), ('i', '64'), ('V', '7'), ('i', '')],
        [('i', ''), ('V', '65'), ('i', ''), ('iv', ''), ('V', '7'), ('i', '')]
    ],
    'phase4': [
        [('i', ''), ('V', '6'), ('i', ''), ('iv', ''), ('i', '64'), ('V', '7'), ('i', '')],
        [('i', ''), ('i', '6'), ('iv', ''), ('ii', 'o6'), ('i', '64'), ('V', '7'), ('i', '')],
        [('i', ''), ('VI', ''), ('ii', 'o6'), ('i', '64'), ('V', '7'), ('i', '')],
        [('i', ''), ('V', '65'), ('i', ''), ('iv', ''), ('i', '64'), ('V', '7'), ('i', '')],
        [('i', ''), ('iv', ''), ('vii', 'o6'), ('i', '6'), ('ii', 'o6'), ('V', '7'), ('i', '')]
    ]
}

def get_progression_for_day(day_num, mode='major', total_days=366):
    """Selects an authentic AP harmonic progression based on dynamic ratio."""
    r = ssg.get_progress_ratio(day_num, total_days)
    prog_db = PROGRESSIONS_MAJOR if mode == 'major' else PROGRESSIONS_MINOR
    if r <= 0.25:
        tier = 'phase1'
    elif r <= 0.50:
        tier = 'phase2'
    elif r <= 0.75:
        tier = 'phase3'
    else:
        tier = 'phase4'
    return random.choice(prog_db[tier]), tier

def get_harmonic_key_for_day(day_num, mode='major', total_days=366):
    """
    Selects a key suitable for harmonic dictation.
    Scales from 0-1 accidentals up to 5-7 accidentals in Phase 4.
    """
    r = ssg.get_progress_ratio(day_num, total_days)
    if mode == 'major':
        if r <= 0.25:
            keys = [('C', 0), ('G', 1), ('F', -1)]
        elif r <= 0.50:
            keys = [('D', 2), ('B-', -2), ('G', 1), ('F', -1)]
        elif r <= 0.75:
            keys = [('A', 3), ('E-', -3), ('D', 2), ('B-', -2)]
        else:
            keys = [('E', 4), ('A-', -4), ('B', 5), ('D-', -5), ('F#', 6), ('C#', 7)]
    else:
        if r <= 0.25:
            keys = [('A', 0), ('E', 1), ('D', -1)]
        elif r <= 0.50:
            keys = [('B', 2), ('G', -2), ('E', 1), ('D', -1)]
        elif r <= 0.75:
            keys = [('F#', 3), ('C', -3), ('B', 2), ('G', -2)]
        else:
            keys = [('C#', 4), ('F', -4), ('G#', 5), ('B-', -5), ('D#', 6), ('A#', 7)]
    return random.choice(keys)

def shift_pitch_octave(p, oct_shift):
    """Shifts a music21 Pitch by oct_shift octaves while strictly preserving its diatonic/enharmonic spelling."""
    cand = copy.deepcopy(p)
    base_oct = p.octave if p.octave is not None else 4
    cand.octave = base_oct + oct_shift
    return cand

def voice_lead_progression(progression, key_name, mode='major', is_two_voice=False):
    """
    Synthesizes SATB four-part (or 2-part if Phase 1) voice leading.
    Returns:
    - chord_events: list of dicts with:
      {'rn': str, 'fig': str, 'label': str, 'dur': float,
       'sop': str, 'alto': str, 'tenor': str, 'bass': str}
    """
    k = music21.key.Key(key_name, mode)
    tonic_pitch = k.tonic

    chord_events = []
    prev_sop_pitch = None
    prev_alto_pitch = None
    prev_tenor_pitch = None

    # Allocate rhythmic durations:
    # 4 to 8 chords evenly across 4 measures in 4/4
    num_chords = len(progression)
    if num_chords <= 4:
        durations = [2.0] * (num_chords - 1) + [4.0]
    elif num_chords <= 6:
        # 6 chords: 2.0 each, last one 2.0 or 4.0
        durations = [2.0] * num_chords
    else:
        durations = [2.0] * num_chords

    for idx, (rn_alone, fig) in enumerate(progression):
        dur = durations[idx] if idx < len(durations) else 2.0
        rn_fig_str = f"{rn_alone}{fig}" if fig else rn_alone

        # Create music21 RomanNumeral object
        try:
            rn_obj = music21.roman.RomanNumeral(rn_fig_str, k)
        except Exception:
            rn_obj = music21.roman.RomanNumeral(rn_alone, k)

        display_label = format_roman_display(rn_alone, fig)

        # 1. Bass voice: defined strictly by inversion/bass note
        bass_p = copy.deepcopy(rn_obj.bass())
        # Ensure bass pitch sits cleanly in bass octave (C2 - D4)
        while bass_p.midi < 36:  # C2
            bass_p = shift_pitch_octave(bass_p, 1)
        while bass_p.midi > 60:  # C4
            bass_p = shift_pitch_octave(bass_p, -1)

        # 2. Soprano voice:
        # Candidate pitches from chord tones in vocal range (C4 - G5, MIDI 60 - 79)
        chord_pitches = list(rn_obj.pitches)
        sop_candidates = []
        for cp in chord_pitches:
            for oct_shift in [-2, -1, 0, 1, 2]:
                cand = shift_pitch_octave(cp, oct_shift)
                if 60 <= cand.midi <= 79:
                    sop_candidates.append(cand)

        if not sop_candidates:
            sop_candidates = [shift_pitch_octave(rn_obj.root(), 0)]

        if idx == 0:
            # First chord: prefer tonic (1) or 3rd or 5th
            tonic_cands = [p for p in sop_candidates if p.pitchClass == tonic_pitch.pitchClass]
            sop_p = tonic_cands[0] if tonic_cands else sop_candidates[0]
        elif idx == num_chords - 1:
            # Final chord: cadence to closest tonic
            tonic_cands = [p for p in sop_candidates if p.pitchClass == tonic_pitch.pitchClass]
            if tonic_cands:
                sop_p = min(tonic_cands, key=lambda p: abs(p.midi - prev_sop_pitch.midi)) if prev_sop_pitch else tonic_cands[0]
            else:
                sop_p = min(sop_candidates, key=lambda p: abs(p.midi - prev_sop_pitch.midi)) if prev_sop_pitch else sop_candidates[0]
        else:
            # Minimum leap from previous soprano note
            sop_p = min(sop_candidates, key=lambda p: abs(p.midi - prev_sop_pitch.midi))

        # 3. Inner voices (Alto and Tenor)
        if is_two_voice:
            alto_p = None
            tenor_p = None
        else:
            # Chord tones needed:
            # Prefer completing 3rd and 5th (and 7th if present)
            needed_classes = [p.pitchClass for p in rn_obj.pitches]
            present_classes = [bass_p.pitchClass, sop_p.pitchClass]
            missing_classes = [pc for pc in needed_classes if pc not in present_classes]

            # Alto candidates (G3 to D5, MIDI 55 to 74)
            alto_candidates = []
            for cp in chord_pitches:
                for oct_shift in [-2, -1, 0, 1, 2]:
                    cand = shift_pitch_octave(cp, oct_shift)
                    if 55 <= cand.midi <= min(74, sop_p.midi):
                        alto_candidates.append(cand)
            if not alto_candidates:
                # Fallback to highest chord tone at or below soprano
                fallback_alto = [
                    shift_pitch_octave(cp, oct_shift)
                    for cp in chord_pitches
                    for oct_shift in [-2, -1, 0, 1]
                    if shift_pitch_octave(cp, oct_shift).midi <= sop_p.midi
                ]
                alto_candidates = [max(fallback_alto, key=lambda p: p.midi)] if fallback_alto else [copy.deepcopy(sop_p)]

            # Prioritize missing chord tones for Alto
            missing_for_alto = [p for p in alto_candidates if p.pitchClass in missing_classes]
            if missing_for_alto:
                if prev_alto_pitch:
                    alto_p = min(missing_for_alto, key=lambda p: abs(p.midi - prev_alto_pitch.midi))
                else:
                    alto_p = missing_for_alto[0]
            else:
                if prev_alto_pitch:
                    alto_p = min(alto_candidates, key=lambda p: abs(p.midi - prev_alto_pitch.midi))
                else:
                    alto_p = alto_candidates[0]

            present_classes.append(alto_p.pitchClass)
            missing_classes = [pc for pc in needed_classes if pc not in present_classes]

            # Tenor candidates (C3 to G4, MIDI 48 to 67)
            tenor_candidates = []
            for cp in chord_pitches:
                for oct_shift in [-2, -1, 0, 1, 2]:
                    cand = shift_pitch_octave(cp, oct_shift)
                    if max(36, bass_p.midi) <= cand.midi <= min(67, alto_p.midi):
                        tenor_candidates.append(cand)
            if not tenor_candidates:
                fallback_tenor = [
                    shift_pitch_octave(cp, oct_shift)
                    for cp in chord_pitches
                    for oct_shift in [-2, -1, 0, 1]
                    if shift_pitch_octave(cp, oct_shift).midi <= alto_p.midi
                ]
                tenor_candidates = [max(fallback_tenor, key=lambda p: p.midi)] if fallback_tenor else [copy.deepcopy(alto_p)]

            missing_for_tenor = [p for p in tenor_candidates if p.pitchClass in missing_classes]
            if missing_for_tenor:
                if prev_tenor_pitch:
                    tenor_p = min(missing_for_tenor, key=lambda p: abs(p.midi - prev_tenor_pitch.midi))
                else:
                    tenor_p = missing_for_tenor[0]
            else:
                if prev_tenor_pitch:
                    tenor_p = min(tenor_candidates, key=lambda p: abs(p.midi - prev_tenor_pitch.midi))
                else:
                    tenor_p = tenor_candidates[0]

        prev_sop_pitch = sop_p
        if alto_p: prev_alto_pitch = alto_p
        if tenor_p: prev_tenor_pitch = tenor_p

        chord_events.append({
            'rn': rn_alone,
            'fig': fig,
            'label': display_label,
            'dur': dur,
            'sop': sop_p.nameWithOctave,
            'alto': alto_p.nameWithOctave if alto_p else None,
            'tenor': tenor_p.nameWithOctave if tenor_p else None,
            'bass': bass_p.nameWithOctave
        })

    return chord_events

def build_harmonic_scores(chord_events, key_name, fifths, mode='major'):
    """
    Constructs the 3 score variations:
    1. full_score: SATB 4 voices with Roman numerals (Full Answer Key)
    2. expected_score: Soprano + Bass only with Roman numerals (Video Answer & Student Target)
    3. student_score: First Soprano note & First Bass note + first Roman numeral given, blank measures
    """
    tempo_bpm = random.choice([66, 70, 72, 76, 80])

    def create_empty_measure(m_num, is_first=False):
        m_tr = music21.stream.Measure(number=m_num)
        m_ba = music21.stream.Measure(number=m_num)
        if is_first:
            m_tr.clef = music21.clef.TrebleClef()
            m_tr.keySignature = music21.key.KeySignature(fifths)
            m_tr.timeSignature = music21.meter.TimeSignature('4/4')
            m_tr.append(music21.tempo.MetronomeMark(number=tempo_bpm, referent=music21.note.Note(type='quarter')))

            m_ba.clef = music21.clef.BassClef()
            m_ba.keySignature = music21.key.KeySignature(fifths)
            m_ba.timeSignature = music21.meter.TimeSignature('4/4')
        return m_tr, m_ba

    # Group chords into 4-beat measures
    measures_data = []
    curr_m = []
    curr_beats = 0.0
    for ch in chord_events:
        curr_m.append(ch)
        curr_beats += ch['dur']
        if curr_beats >= 4.0:
            measures_data.append(curr_m)
            curr_m = []
            curr_beats = 0.0
    if curr_m:
        measures_data.append(curr_m)

    num_measures = len(measures_data)

    # --- 1. FULL SATB SCORE ---
    full_score = music21.stream.Score()
    p_full_tr = music21.stream.Part()
    p_full_ba = music21.stream.Part()

    for m_idx, m_chords in enumerate(measures_data):
        m_tr, m_ba = create_empty_measure(m_idx + 1, is_first=(m_idx == 0))
        for ch in m_chords:
            # Treble staff (Alto & Soprano)
            if ch['alto']:
                n_sop = music21.note.Note(ch['sop'], quarterLength=ch['dur'])
                n_sop.volume.velocity = 100
                n_alt = music21.note.Note(ch['alto'], quarterLength=ch['dur'])
                n_alt.volume.velocity = 45
                c_tr = music21.chord.Chord([n_alt, n_sop], quarterLength=ch['dur'])
                m_tr.append(c_tr)
            else:
                n_sop = music21.note.Note(ch['sop'], quarterLength=ch['dur'])
                n_sop.volume.velocity = 100
                m_tr.append(n_sop)

            # Bass staff (Bass & Tenor) + Roman Numeral lyric
            if ch['tenor']:
                n_bas = music21.note.Note(ch['bass'], quarterLength=ch['dur'])
                n_bas.volume.velocity = 100
                n_ten = music21.note.Note(ch['tenor'], quarterLength=ch['dur'])
                n_ten.volume.velocity = 45
                c_ba = music21.chord.Chord([n_bas, n_ten], quarterLength=ch['dur'])
                c_ba.addLyric(ch['label'])
                m_ba.append(c_ba)
            else:
                n_bas = music21.note.Note(ch['bass'], quarterLength=ch['dur'])
                n_bas.volume.velocity = 100
                n_bas.addLyric(ch['label'])
                m_ba.append(n_bas)

        if m_idx == num_measures - 1:
            m_tr.rightBarline = music21.bar.Barline('final')
            m_ba.rightBarline = music21.bar.Barline('final')
        p_full_tr.append(m_tr)
        p_full_ba.append(m_ba)

    full_score.append(p_full_tr)
    full_score.append(p_full_ba)

    # --- 2. EXPECTED STUDENT ANSWER (Soprano & Bass only + Roman Numerals) ---
    exp_score = music21.stream.Score()
    p_exp_tr = music21.stream.Part()
    p_exp_ba = music21.stream.Part()

    for m_idx, m_chords in enumerate(measures_data):
        m_tr, m_ba = create_empty_measure(m_idx + 1, is_first=(m_idx == 0))
        for ch in m_chords:
            n_sop = music21.note.Note(ch['sop'], quarterLength=ch['dur'])
            m_tr.append(n_sop)
            n_bas = music21.note.Note(ch['bass'], quarterLength=ch['dur'])
            n_bas.addLyric(ch['label'])
            m_ba.append(n_bas)

        if m_idx == num_measures - 1:
            m_tr.rightBarline = music21.bar.Barline('final')
            m_ba.rightBarline = music21.bar.Barline('final')
        p_exp_tr.append(m_tr)
        p_exp_ba.append(m_ba)

    exp_score.append(p_exp_tr)
    exp_score.append(p_exp_ba)

    # --- 3. STUDENT BLANK WORKSHEET ---
    stud_score = music21.stream.Score()
    p_stud_tr = music21.stream.Part()
    p_stud_ba = music21.stream.Part()

    first_given = False
    for m_idx, m_chords in enumerate(measures_data):
        m_tr, m_ba = create_empty_measure(m_idx + 1, is_first=(m_idx == 0))
        for ch in m_chords:
            if not first_given:
                n_sop = music21.note.Note(ch['sop'], quarterLength=ch['dur'])
                n_bas = music21.note.Note(ch['bass'], quarterLength=ch['dur'])
                n_bas.addLyric(ch['label'])
                m_tr.append(n_sop)
                m_ba.append(n_bas)
                first_given = True
            else:
                # Add rests preserving chord durations so Measure 1 and subsequent measures maintain equal, open spacing
                r_tr = music21.note.Rest(quarterLength=ch['dur'])
                r_ba = music21.note.Rest(quarterLength=ch['dur'])
                m_tr.append(r_tr)
                m_ba.append(r_ba)

        if m_idx == num_measures - 1:
            m_tr.rightBarline = music21.bar.Barline('final')
            m_ba.rightBarline = music21.bar.Barline('final')
        p_stud_tr.append(m_tr)
        p_stud_ba.append(m_ba)

    stud_score.append(p_stud_tr)
    stud_score.append(p_stud_ba)

    return full_score, exp_score, stud_score, tempo_bpm

def render_score_to_cropped_png(score, out_xml_path, out_png_path):
    """Writes score to MusicXML, strips metadata, hides blank rests, and renders cropped PNG via MuseScore."""
    os.makedirs(os.path.dirname(out_xml_path), exist_ok=True)
    score.write('musicxml', fp=out_xml_path)

    tree = ET.parse(out_xml_path)
    root = tree.getroot()
    for tag in ['work', 'identification', 'movement-title']:
        el = root.find(tag)
        if el is not None: root.remove(el)
    for credit in root.findall('credit'):
        root.remove(credit)
    for print_el in root.findall('.//print'):
        if 'new-page' in print_el.attrib:
            del print_el.attrib['new-page']

    # Hide all rests on print so student worksheets have spacious, open measures
    for note in root.findall('.//note'):
        if note.find('rest') is not None:
            note.set('print-object', 'no')

    tree.write(out_xml_path)

    temp_dir = tempfile.mkdtemp(prefix="harm_render_")
    try:
        temp_png_base = os.path.join(temp_dir, "render.png")
        cmd = [MUSESCORE_BIN, out_xml_path, "-o", temp_png_base]
        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        rendered_png = temp_png_base.replace(".png", "-1.png")
        if not os.path.exists(rendered_png):
            if os.path.exists(temp_png_base):
                rendered_png = temp_png_base
            else:
                files = os.listdir(temp_dir)
                found = [f for f in files if f.startswith("render") and f.endswith(".png")]
                if found:
                    rendered_png = os.path.join(temp_dir, sorted(found)[0])

        if os.path.exists(rendered_png):
            shutil.copy(rendered_png, out_png_path)
            ssg.crop_image_whitespace(out_png_path, margin=20)
        else:
            raise RuntimeError(f"MuseScore failed to render {out_xml_path}")
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    return out_png_path

def generate_harmonic_audio(full_score, out_mp3_path):
    """
    Exports MP3 from MIDI (preserving lower velocity on inner voices so outer voices stand out)
    and peak normalizes to 0.0 dB.
    """
    os.makedirs(os.path.dirname(out_mp3_path), exist_ok=True)
    temp_dir = tempfile.mkdtemp(prefix="harm_audio_")
    try:
        raw_mid = os.path.join(temp_dir, "raw.mid")
        if hasattr(full_score, 'write'):
            full_score.write('midi', fp=raw_mid)
        else:
            shutil.copy(full_score, raw_mid)

        raw_mp3 = os.path.join(temp_dir, "raw.mp3")
        cmd = [MUSESCORE_BIN, raw_mid, "-o", raw_mp3]
        subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        if not os.path.exists(raw_mp3) or os.path.getsize(raw_mp3) == 0:
            raise RuntimeError("MuseScore failed to export harmonic MP3")

        cmd_detect = ["ffmpeg", "-i", raw_mp3, "-filter:a", "volumedetect", "-f", "null", "/dev/null"]
        res = subprocess.run(cmd_detect, stderr=subprocess.PIPE, stdout=subprocess.PIPE)
        output = res.stderr.decode()

        match = re.search(r"max_volume:\s+(-?\d+\.\d+)\s+dB", output)
        if match:
            max_vol = float(match.group(1))
            diff = -max_vol
            if diff > 0.1:
                cmd_adj = ["ffmpeg", "-y", "-i", raw_mp3, "-filter:a", f"volume={diff:.1f}dB", out_mp3_path]
                subprocess.run(cmd_adj, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            else:
                shutil.copy(raw_mp3, out_mp3_path)
        else:
            shutil.copy(raw_mp3, out_mp3_path)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    return out_mp3_path

def generate_harmonic_rehearsal_video(base_title, student_png, expected_png, full_answer_png,
                                      norm_mp3, out_mp4_path,
                                      pause1_dur=30, pause2_dur=30, ans_dur=120,
                                      is_cancelled_callback=None, progress_callback=None):
    """
    Compiles full harmonic rehearsal video (.mp4):
    - 3 Playings with Student Grand Staff
    - Two 30-second live countdown pauses
    - 2-Minute Answer Reveal displaying Expected Student Answer (Soprano & Bass) alongside Full Clarification Answer
    """
    os.makedirs(os.path.dirname(out_mp4_path), exist_ok=True)
    temp_dir = tempfile.mkdtemp(prefix="harm_vid_")
    try:
        def check_cancelled():
            if is_cancelled_callback and is_cancelled_callback():
                raise InterruptedError("Harmonic video generation cancelled by user.")

        def update_progress(desc):
            if progress_callback: progress_callback(desc)

        W, H = 1280, 720
        bg_color = (15, 23, 42)
        card_bg = (255, 255, 255)

        try:
            font_title = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 36)
            font_sub = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 24)
            font_badge = ImageFont.truetype('/System/Library/Fonts/Helvetica.ttc', 16)
        except IOError:
            font_title = font_sub = font_badge = ImageFont.load_default()

        # Helper: Single-card slide (for Student Worksheet during plays & pauses)
        def make_student_slide(sub_text, sub_color, countdown_sec=None):
            img = Image.new('RGB', (W, H), color=bg_color)
            draw = ImageDraw.Draw(img)
            draw.text((60, 40), base_title, fill=(248, 250, 252), font=font_title)
            draw.text((60, 88), sub_text, fill=sub_color, font=font_sub)

            # Center Card for Grand Staff
            card_x1, card_y1, card_x2, card_y2 = 50, 140, W - 50, H - 50
            card_w, card_h = card_x2 - card_x1, card_y2 - card_y1
            draw.rounded_rectangle([card_x1, card_y1, card_x2, card_y2], radius=12, fill=card_bg, outline=(51, 65, 85), width=2)

            if os.path.exists(student_png):
                not_img = Image.open(student_png)
                ratio = min((card_w - 40) / max(1, not_img.width), (card_h - 40) / max(1, not_img.height))
                new_w = max(1, int(not_img.width * ratio))
                new_h = max(1, int(not_img.height * ratio))
                not_resized = not_img.resize((new_w, new_h), Image.Resampling.LANCZOS)
                paste_x = card_x1 + (card_w - new_w) // 2
                paste_y = card_y1 + (card_h - new_h) // 2
                img.paste(not_resized, (paste_x, paste_y), mask=not_resized if not_resized.mode == 'RGBA' else None)

            return img

        # Helper: Dual Answer Slide (Expected Soprano/Bass on top/left, Full 4-Voice SATB on bottom/right)
        def make_answer_slide():
            img = Image.new('RGB', (W, H), color=bg_color)
            draw = ImageDraw.Draw(img)
            draw.text((60, 36), base_title, fill=(248, 250, 252), font=font_title)
            draw.text((60, 82), "Answer Key • Expected (Soprano & Bass) + Full SATB Clarification", fill=(52, 211, 153), font=font_sub)

            # Two vertical cards stacked
            # Card 1: Expected Student Answer (Soprano & Bass)
            c1_x1, c1_y1, c1_x2, c1_y2 = 50, 130, W - 50, 400
            w1, h1 = c1_x2 - c1_x1, c1_y2 - c1_y1
            draw.rounded_rectangle([c1_x1, c1_y1, c1_x2, c1_y2], radius=10, fill=card_bg, outline=(52, 211, 153), width=2)
            draw.text((c1_x1 + 15, c1_y1 + 8), "Expected Student Notation (Soprano + Bass + Roman Numerals)", fill=(15, 23, 42), font=font_badge)

            if os.path.exists(expected_png):
                e_img = Image.open(expected_png)
                ratio1 = min((w1 - 40) / max(1, e_img.width), (h1 - 45) / max(1, e_img.height))
                nw1 = max(1, int(e_img.width * ratio1))
                nh1 = max(1, int(e_img.height * ratio1))
                res1 = e_img.resize((nw1, nh1), Image.Resampling.LANCZOS)
                img.paste(res1, (c1_x1 + (w1 - nw1)//2, c1_y1 + 30 + (h1 - 35 - nh1)//2), mask=res1 if res1.mode == 'RGBA' else None)

            # Card 2: Full 4-Voice Clarification
            c2_x1, c2_y1, c2_x2, c2_y2 = 50, 420, W - 50, 690
            w2, h2 = c2_x2 - c2_x1, c2_y2 - c2_y1
            draw.rounded_rectangle([c2_x1, c2_y1, c2_x2, c2_y2], radius=10, fill=card_bg, outline=(56, 189, 248), width=2)
            draw.text((c2_x1 + 15, c2_y1 + 8), "Full 4-Voice Sound Clarification (All Notes Played)", fill=(15, 23, 42), font=font_badge)

            if os.path.exists(full_answer_png):
                f_img = Image.open(full_answer_png)
                ratio2 = min((w2 - 40) / max(1, f_img.width), (h2 - 45) / max(1, f_img.height))
                nw2 = max(1, int(f_img.width * ratio2))
                nh2 = max(1, int(f_img.height * ratio2))
                res2 = f_img.resize((nw2, nh2), Image.Resampling.LANCZOS)
                img.paste(res2, (c2_x1 + (w2 - nw2)//2, c2_y1 + 30 + (h2 - 35 - nh2)//2), mask=res2 if res2.mode == 'RGBA' else None)

            return img

        # Segment compilation helpers
        def compile_play_seg(seg_num, word, out_path):
            check_cancelled()
            slide = make_student_slide(f"{word} Playing ({seg_num} of 3) • Listen carefully", (56, 189, 248))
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

        def compile_pause_seg(seg_num, duration, out_path):
            check_cancelled()
            frames_dir = os.path.join(temp_dir, f"frames_{seg_num}")
            os.makedirs(frames_dir, exist_ok=True)
            for s in range(duration, 0, -1):
                slide = make_student_slide(f"Next Playing in: {s:02d}s • Working Time", (251, 191, 36))
                slide.save(os.path.join(frames_dir, f"frame_{duration - s + 1:03d}.png"))

            cmd = [
                "ffmpeg", "-y",
                "-r", "1", "-f", "image2", "-i", os.path.join(frames_dir, "frame_%03d.png"),
                "-f", "lavfi", "-i", "anullsrc=r=44100:channel_layout=stereo",
                "-c:v", "libx264", "-c:a", "aac", "-b:v", "150k", "-r", "5",
                "-pix_fmt", "yuv420p", "-t", str(duration),
                out_path
            ]
            subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)

        def compile_answer_seg(duration, out_path):
            check_cancelled()
            slide = make_answer_slide()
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

        update_progress("Stitching final Harmonic Dictation video...")
        concat_list = os.path.join(temp_dir, "concat.txt")
        with open(concat_list, "w") as f:
            for seg in [p1, pause1, p2, pause2, p3, ans]:
                f.write(f"file '{seg}'\n")

        cmd_concat = ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list, "-c", "copy", out_mp4_path]
        res_concat = subprocess.run(cmd_concat, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if res_concat.returncode != 0:
            raise RuntimeError(f"FFmpeg harmonic video concatenation failed: {res_concat.stderr.decode()}")

    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)

    return out_mp4_path

def generate_and_export_harmonic_dictation(day_num, mode='major', output_dir='.', total_days=366,
                                          gen_student=True, gen_expected=True, gen_full=True,
                                          gen_audio=True, gen_video=True,
                                          is_cancelled_callback=None, progress_callback=None):
    """
    High-level generator for a single Harmonic Dictation day:
    Produces:
    - Expected Student Answer (Soprano & Bass + Roman numerals)
    - Full Clarification Answer Key (SATB + Roman numerals)
    - Student Worksheet (Blank measures with starting notes)
    - Peak Normalized 0dB Audio (MP3)
    - Rehearsal Video (MP4) with 3 plays, 30s countdowns, and dual answer reveal
    """
    pad_len = max(3, len(str(total_days)))
    base_name = f"Harmonic_Day_{day_num:0{pad_len}d}_{mode.capitalize()}"
    base_title = f"Harmonic Dictation — Day {day_num:0{pad_len}d}/{total_days} ({mode.capitalize()})"

    os.makedirs(output_dir, exist_ok=True)

    progression, tier = get_progression_for_day(day_num, mode, total_days)
    key_name, fifths = get_harmonic_key_for_day(day_num, mode, total_days)

    is_two_voice = (tier == 'phase1')
    chord_events = voice_lead_progression(progression, key_name, mode, is_two_voice=is_two_voice)

    full_score, exp_score, stud_score, tempo_bpm = build_harmonic_scores(chord_events, key_name, fifths, mode)

    # 1. Full Answer XML & PNG
    full_xml_path = os.path.join(output_dir, f"{base_name}_Full_Answer.musicxml")
    full_png_path = os.path.join(output_dir, f"{base_name}_Full_Answer.png")
    render_score_to_cropped_png(full_score, full_xml_path, full_png_path)

    # 2. Expected Student Answer XML & PNG
    exp_xml_path = os.path.join(output_dir, f"{base_name}_Expected.musicxml")
    exp_png_path = os.path.join(output_dir, f"{base_name}_Expected.png")
    render_score_to_cropped_png(exp_score, exp_xml_path, exp_png_path)

    # 3. Student Worksheet XML & PNG
    stud_xml_path = os.path.join(output_dir, f"{base_name}_Student.musicxml")
    stud_png_path = os.path.join(output_dir, f"{base_name}_Student.png")
    render_score_to_cropped_png(stud_score, stud_xml_path, stud_png_path)

    # 4. Normalized Audio (MP3)
    norm_mp3_path = os.path.join(output_dir, f"{base_name}.mp3")
    if gen_audio or gen_video:
        generate_harmonic_audio(full_score, norm_mp3_path)

    # 5. Rehearsal Video (MP4)
    out_mp4_path = os.path.join(output_dir, f"{base_name}.mp4")
    if gen_video:
        generate_harmonic_rehearsal_video(
            base_title=base_title,
            student_png=stud_png_path,
            expected_png=exp_png_path,
            full_answer_png=full_png_path,
            norm_mp3=norm_mp3_path,
            out_mp4_path=out_mp4_path,
            pause1_dur=30,
            pause2_dur=30,
            ans_dur=120,
            is_cancelled_callback=is_cancelled_callback,
            progress_callback=progress_callback
        )

    # Clean up unselected outputs
    if not gen_student:
        if os.path.exists(stud_png_path): os.remove(stud_png_path)
        if os.path.exists(stud_xml_path): os.remove(stud_xml_path)

    if not gen_expected:
        if os.path.exists(exp_png_path): os.remove(exp_png_path)
        if os.path.exists(exp_xml_path): os.remove(exp_xml_path)

    if not gen_full:
        if os.path.exists(full_png_path): os.remove(full_png_path)
        if os.path.exists(full_xml_path): os.remove(full_xml_path)

    if not gen_audio and not gen_video:
        if os.path.exists(norm_mp3_path): os.remove(norm_mp3_path)

    roman_labels = " - ".join([ch['label'] for ch in chord_events])

    info = {
        'day': day_num,
        'total_days': total_days,
        'tier': tier,
        'mode': mode,
        'key': key_name,
        'tempo': tempo_bpm,
        'progression': roman_labels,
        'student_png': stud_png_path if os.path.exists(stud_png_path) else None,
        'expected_png': exp_png_path if os.path.exists(exp_png_path) else None,
        'full_png': full_png_path if os.path.exists(full_png_path) else None,
        'mp3': norm_mp3_path if os.path.exists(norm_mp3_path) else None,
        'mp4': out_mp4_path if os.path.exists(out_mp4_path) else None
    }
    return info
