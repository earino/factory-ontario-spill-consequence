import pathlib
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from source_io import fetch

TARGET = 'moderate_or_worse_consequence'
ID_COL = 'reference_number'
TIME_COL = 'report_datetime'
FEATURES = [
    'contaminant_name',
    'contaminant_amount',
    'contaminant_unit',
    'material_type',
    'receiving_media',
    'sector_type',
    'source_type',
    'incident_event',
    'incident_reason',
    'site_municipality',
    'report_month',
    'report_hour',
]
OUT_COLUMNS = [ID_COL, TIME_COL] + FEATURES + [TARGET]

URLS = [
    (2023, 'https://files.ontario.ca/moe_mapping/downloads/4Other/SAC/spill_occurrences_2023.xlsx', 'spill_occurrences_2023.xlsx'),
    (2024, 'https://files.ontario.ca/moe_mapping/downloads/4Other/SAC/spill_occurrences_2024.xlsx', 'spill_occurrences_2024.xlsx'),
    (2025, 'https://files.ontario.ca/moe_mapping/downloads/4Other/SAC/spill_occurrences_2025.csv', 'spill_occurrences_2025.csv'),
]

REQUIRED = [
    'reference_number',
    'date_reported',
    'time_reported',
    'contaminant_name',
    'contaminant_amount',
    'contaminant_unit',
    'material_type',
    'receiving_media',
    'consequence',
    'sector_type',
    'source_type',
    'incident_event',
    'incident_reason',
    'site_municipality',
]

ALIASES = {
    'reference_number': ['reference number', 'reference no', 'ref number', 'ref no', 'reference', 'spill reference number'],
    'date_reported': ['date reported', 'reported date', 'date of report'],
    'time_reported': ['time reported', 'reported time', 'time of report'],
    'contaminant_name': ['contaminant name', 'contaminant', 'substance name', 'substance'],
    'contaminant_amount': ['contaminant amount', 'amount', 'quantity', 'quantity spilled'],
    'contaminant_unit': ['contaminant unit', 'unit', 'units', 'unit of measure'],
    'material_type': ['material type', 'material', 'material category'],
    'receiving_media': ['receiving media', 'receiving medium', 'environmental medium', 'media'],
    'consequence': ['health environment consequence', 'health environmental consequence', 'health and environment consequence', 'health env consequence', 'consequence'],
    'sector_type': ['sector type', 'sector', 'industry sector'],
    'source_type': ['source type', 'source', 'source category'],
    'incident_event': ['incident event', 'event type', 'incident type', 'event'],
    'incident_reason': ['incident reason', 'reason', 'cause', 'incident cause'],
    'site_municipality': ['site municipality', 'municipality', 'city', 'location'],
}

def _clean(v: Any) -> str:
    if v is None:
        return ''
    try:
        if pd.isna(v):
            return ''
    except Exception:
        pass
    s = str(v).strip()
    if s.lower() in ('nan', 'nat', 'none', '<na>', 'null'):
        return ''
    return s

def _canon(v: Any) -> str:
    s = _clean(v).lower().replace('&', ' and ')
    chars = []
    for ch in s:
        chars.append(ch if ch.isalnum() else ' ')
    return ' '.join(''.join(chars).split())

def _find_col(headers: List[str], aliases: List[str]) -> Optional[str]:
    by_canon = {}
    for h in headers:
        by_canon.setdefault(_canon(h), []).append(h)
    for a in aliases:
        ca = _canon(a)
        if ca in by_canon:
            return by_canon[ca][0]
    for a in aliases:
        ca = _canon(a)
        if len(ca) < 4:
            continue
        matches = [h for h in headers if ca in _canon(h)]
        if len(matches) == 1:
            return matches[0]
    return None

def _try_map(headers: List[str]) -> Tuple[Dict[str, str], List[str]]:
    mapping: Dict[str, str] = {}
    missing: List[str] = []
    for key, aliases in ALIASES.items():
        col = _find_col(headers, aliases)
        if col is None:
            missing.append(key)
        else:
            mapping[key] = col
    return mapping, missing

def _map_headers(headers: List[str]) -> Dict[str, str]:
    mapping, missing = _try_map(headers)
    if missing:
        raise AssertionError(missing)
    return mapping

def _load_annual(path: Path) -> List[Tuple[str, pd.DataFrame]]:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == '.csv':
        errors = []
        for enc in ('utf-8-sig', 'latin-1'):
            try:
                df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding=enc)
                return [(path.name + ' csv encoding ' + enc, df)]
            except UnicodeDecodeError as exc:
                errors.append(str(exc))
            except Exception as exc:
                errors.append(str(exc))
                break
        raise AssertionError('Could not read CSV ' + str(path.name) + ' errors ' + repr(errors)[:600])
    book = pd.ExcelFile(path, engine='openpyxl')
    names = [str(s) for s in list(book.sheet_names)[:4]]
    tables: List[Tuple[str, pd.DataFrame]] = []
    for sheet in names:
        try:
            tables.append((path.name + ' sheet ' + sheet + ' header_row_1', book.parse(sheet, dtype=str, header=0)))
        except Exception:
            continue
    for sheet in names:
        for hdr in (1, 2):
            try:
                tables.append((path.name + ' sheet ' + sheet + ' header_row_' + str(hdr + 1), book.parse(sheet, dtype=str, header=hdr)))
            except Exception:
                continue
    return tables

def _parse_date(v: Any) -> Optional[date]:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = _clean(v)
    if not s:
        return None
    head = s.replace('T', ' ').split(' ')[0].strip()
    if head.isdigit():
        try:
            f = float(head)
            if 20000 <= f <= 80000:
                return (datetime(1899, 12, 30) + timedelta(days=f)).date()
        except Exception:
            pass
    for fmt in ('%Y/%m/%d', '%Y-%m-%d', '%m/%d/%Y', '%d/%m/%Y', '%Y.%m.%d'):
        try:
            return datetime.strptime(head, fmt).date()
        except Exception:
            pass
    return None

def _parse_time(v: Any) -> Optional[time]:
    if isinstance(v, datetime):
        return v.time()
    if isinstance(v, time):
        return v
    s = _clean(v).upper()
    if not s:
        return None
    try:
        frac = float(s)
        if 0.0 <= frac < 1.0:
            total = int(round(frac * 86400)) % 86400
            return time(total // 3600, (total % 3600) // 60, total % 60)
    except Exception:
        pass
    ampm = None
    if 'AM' in s:
        ampm = 'AM'
        s = s.replace('AM', '')
    elif 'PM' in s:
        ampm = 'PM'
        s = s.replace('PM', '')
    s = s.replace('T', ' ').strip()
    if ' ' in s:
        s = s.split()[-1]
    parts = s.split(':')
    if len(parts) < 2:
        return None
    try:
        h = int(parts[0])
        mi = int(parts[1])
        sec = int(float(parts[2])) if len(parts) > 2 and parts[2] != '' else 0
    except Exception:
        return None
    if ampm:
        if h < 1 or h > 12:
            return None
        if h == 12:
            h = 0
        if ampm == 'PM':
            h += 12
    if h < 0 or h > 23 or mi < 0 or mi > 59 or sec < 0 or sec > 59:
        return None
    return time(h, mi, sec)

def _combine_datetime(d: Optional[date], t: Optional[time]) -> str:
    if not isinstance(d, date):
        return ''
    if not isinstance(t, time):
        t = time(0, 0, 0)
    return datetime.combine(d, t).strftime('%Y-%m-%dT%H:%M:%S')

def _norm_label(v: Any) -> str:
    s = _clean(v).lower().replace('&', ' and ')
    chars = []
    for ch in s:
        chars.append(ch if ch.isalnum() else ' ')
    return ' '.join(''.join(chars).split())

def _map_label(norm: str) -> Optional[int]:
    if norm in ('low', 'not anticipated'):
        return 0
    if norm in ('moderate', 'high'):
        return 1
    return None

def _int_or_blank(v: Any) -> str:
    if v is None:
        return ''
    try:
        if pd.isna(v):
            return ''
    except Exception:
        pass
    if isinstance(v, str) and v.strip() == '':
        return ''
    try:
        return str(int(v))
    except Exception:
        return _clean(v)

def _prepare(df: pd.DataFrame, mapping: Dict[str, str], source_year: int, file_order: int) -> pd.DataFrame:
    n = len(df)
    out = pd.DataFrame(index=list(range(n)))
    for key in ('reference_number', 'contaminant_name', 'contaminant_amount', 'contaminant_unit', 'material_type', 'receiving_media', 'sector_type', 'source_type', 'incident_event', 'incident_reason', 'site_municipality'):
        out[key] = df[mapping[key]].reset_index(drop=True).map(_clean)
    out['_consequence_raw'] = df[mapping['consequence']].reset_index(drop=True).map(_clean)
    out['_consequence_norm'] = out['_consequence_raw'].map(_norm_label)
    out['_report_date'] = df[mapping['date_reported']].reset_index(drop=True).map(_parse_date)
    out['_report_time'] = df[mapping['time_reported']].reset_index(drop=True).map(_parse_time)
    out['_source_year'] = int(source_year)
    out['_file_order'] = int(file_order)
    out['_row_order'] = list(range(n))
    out[TIME_COL] = [_combine_datetime(d, t) for d, t in zip(out['_report_date'], out['_report_time'])]
    out['report_month'] = [d.month if isinstance(d, date) else '' for d in out['_report_date']]
    out['report_hour'] = [t.hour if isinstance(t, time) else '' for t in out['_report_time']]
    out['_report_year'] = [d.year if isinstance(d, date) else None for d in out['_report_date']]
    out['_label'] = out['_consequence_norm'].map(_map_label)
    return out

def build(output: pathlib.Path, cache: pathlib.Path):
    output = Path(output)
    cache = Path(cache)
    public_dir = output / 'public'
    private_dir = output / 'private'
    public_dir.mkdir(parents=True, exist_ok=True)
    private_dir.mkdir(parents=True, exist_ok=True)
    checks: List[Dict[str, Any]] = []
    prepared: List[pd.DataFrame] = []
    for file_order, (year, url, name) in enumerate(URLS):
        path = Path(fetch(url, cache, name))
        size = path.stat().st_size
        file_ok = bool(size > 0)
        checks.append({
            'check': 'annual source file exists for ' + str(year),
            'observed': str(size) + ' bytes at ' + path.name,
            'expected': 'nonempty downloaded annual file',
            'passed': file_ok,
        })
        if not file_ok:
            raise AssertionError('Empty source file: ' + str(name))
        tables = _load_annual(path)
        chosen = None
        attempts = []
        for member, df in tables:
            headers = [str(c) for c in df.columns]
            mapping, missing = _try_map(headers)
            if not missing and len(df) > 0:
                chosen = (member, df, mapping, headers)
                break
            attempts.append({'member': member, 'headers': headers[:40], 'missing': missing, 'rows': int(len(df))})
        mapped_ok = chosen is not None
        checks.append({
            'check': 'header mapping for ' + str(year),
            'observed': ('selected member ' + str(chosen[0]) + ' with ' + str(len(chosen[3])) + ' columns and ' + str(len(chosen[2])) + ' mapped fields') if mapped_ok else ('no readable member mapped all declared fields; attempts ' + repr(attempts)[:2500]),
            'expected': 'a table member exposing all declared publisher fields with at least one data row',
            'passed': mapped_ok,
        })
        if not mapped_ok:
            detail = ('Header mapping failed for annual file ' + str(name) + '. Attempted members and missing fields: ' + repr(attempts))
            raise AssertionError(detail[:4000])
        member, df, mapping, headers = chosen
        rows_ok = bool(len(df) > 0)
        checks.append({
            'check': 'annual source rows for ' + str(year),
            'observed': str(len(df)) + ' rows in ' + str(member),
            'expected': 'nonempty annual data table',
            'passed': rows_ok,
        })
        if not rows_ok:
            raise AssertionError('No data rows in ' + str(name))
        prepared.append(_prepare(df, mapping, int(year), int(file_order)))
    all_rec = pd.concat(prepared, ignore_index=True)
    raw_count = int(len(all_rec))
    ref_ok = all_rec[ID_COL] != ''
    date_ok = all_rec['_report_date'].notna()
    name_ok = all_rec['contaminant_name'] != ''
    media_ok = all_rec['receiving_media'] != ''
    in_window = all_rec['_report_date'].map(lambda d: isinstance(d, date) and date(2023, 1, 1) <= d < date(2026, 1, 1))
    base = ref_ok & date_ok & name_ok & media_ok & in_window
    base_count = int(base.sum())
    out_of_window = int((ref_ok & date_ok & name_ok & media_ok & (~in_window)).sum())
    missing_ref = int((~ref_ok).sum())
    missing_date = int((~date_ok).sum())
    missing_name = int((~name_ok).sum())
    missing_media = int((~media_ok).sum())
    checks.append({
        'check': 'frozen population fields and report window',
        'observed': str(base_count) + ' eligible rows of ' + str(raw_count) + ' raw rows; ' + str(out_of_window) + ' otherwise-populated rows outside 2023-2025 excluded; missing id ' + str(missing_ref) + ', unparseable date ' + str(missing_date) + ', missing contaminant name ' + str(missing_name) + ', missing receiving media ' + str(missing_media),
        'expected': 'nonempty Reference Number, parseable Date Reported in 2023-2025, nonmissing Contaminant Name and Receiving Media',
        'passed': bool(base_count > 0),
    })
    if base_count == 0:
        raise AssertionError('No rows satisfy the frozen population: ' + str(raw_count) + ' raw rows, ' + str(out_of_window) + ' outside window')
    cand = all_rec.loc[base].copy()
    cand['_priority'] = [0 if int(y) == int(sy) else 1 for y, sy in zip(cand['_report_year'], cand['_source_year'])]
    cand['_newer_source'] = -cand['_source_year'].astype(int)
    cand = cand.sort_values([ID_COL, '_priority', '_newer_source', '_file_order', '_row_order'], kind='mergesort')
    before_dedup = int(len(cand))
    dedup = cand.drop_duplicates(subset=[ID_COL], keep='first').copy()
    dropped = before_dedup - int(len(dedup))
    unique_ok = bool(dedup[ID_COL].nunique() == len(dedup) and (dedup[ID_COL] != '').all())
    checks.append({
        'check': 'reference number uniqueness after source-year dedupe',
        'observed': str(len(dedup)) + ' unique IDs from ' + str(before_dedup) + ' eligible rows; ' + str(dropped) + ' duplicate rows removed; distinct IDs ' + str(int(dedup[ID_COL].nunique())),
        'expected': 'one row per Reference Number',
        'passed': unique_ok,
    })
    if not unique_ok:
        raise AssertionError('Reference Number dedupe failed: ' + str(len(dedup)) + ' rows, ' + str(int(dedup[ID_COL].nunique())) + ' unique IDs')
    dedup['_label_num'] = pd.to_numeric(dedup['_label'], errors='coerce')
    consequence_counts = {str(k): int(v) for k, v in dedup['_consequence_norm'].value_counts(dropna=False).items()}
    unknown_values = sorted({str(v) for v in dedup.loc[dedup['_label'].isna(), '_consequence_norm'].unique()})
    labeled = dedup.loc[dedup['_label_num'].notna()].copy()
    labeled[TARGET] = labeled['_label_num'].astype(int)
    known_values = {'low', 'not anticipated', 'moderate', 'high'}
    label_ok = bool(len(labeled) > 0 and set(labeled['_consequence_norm'].unique()).issubset(known_values))
    checks.append({
        'check': 'consequence label mapping and exclusions',
        'observed': 'counts ' + repr(consequence_counts) + '; excluded unrecognized or unknown values ' + repr(unknown_values) + '; labeled rows ' + str(len(labeled)),
        'expected': 'Low and Not Anticipated map to zero; Moderate and High map to one; Unknown and every other value are excluded and never negative',
        'passed': label_ok,
    })
    if not label_ok:
        raise AssertionError('No recognized consequence labels or labels outside the mapping: ' + repr(consequence_counts))
    split_map = []
    for d in labeled['_report_date']:
        if isinstance(d, date) and date(2023, 1, 1) <= d < date(2024, 1, 1):
            split_map.append('train')
        elif isinstance(d, date) and date(2024, 1, 1) <= d < date(2025, 1, 1):
            split_map.append('eval')
        elif isinstance(d, date) and date(2025, 1, 1) <= d < date(2026, 1, 1):
            split_map.append('holdout')
        else:
            split_map.append(None)
    labeled['_split'] = split_map
    split_counts = {str(k): int(v) for k, v in labeled['_split'].value_counts(dropna=False).items()}
    split_ok = bool(all(split_counts.get(k, 0) > 0 for k in ('train', 'eval', 'holdout')) and labeled['_split'].notna().all())
    checks.append({
        'check': 'fixed chronological split rows',
        'observed': repr(split_counts),
        'expected': 'nonempty train 2023, eval 2024, holdout 2025 by report date',
        'passed': split_ok,
    })
    if not split_ok:
        raise AssertionError('Split assignment failed: ' + repr(split_counts))
    target_values = sorted(int(x) for x in labeled[TARGET].unique())
    target_ok = bool(set(target_values).issubset({0, 1}) and len(target_values) > 0)
    checks.append({
        'check': 'binary target values',
        'observed': repr(target_values),
        'expected': 'target values subset of zero and one',
        'passed': target_ok,
    })
    if not target_ok:
        raise AssertionError('Target is not binary: ' + repr(target_values))
    posthoc = {'health environment consequence', 'health environmental consequence', 'environmental impact', 'consequence'}
    leak = [c for c in OUT_COLUMNS if _canon(c) in posthoc and c != TARGET]
    leak_ok = bool(len(leak) == 0)
    checks.append({
        'check': 'post-report columns excluded from features',
        'observed': 'output columns ' + repr(OUT_COLUMNS) + '; post-report names present ' + repr(leak),
        'expected': 'no consequence or environmental-impact source column is used as a feature',
        'passed': leak_ok,
    })
    if not leak_ok:
        raise AssertionError('Post-report columns leaked into output: ' + repr(leak))
    hour_vals = [int(v) for v in labeled['report_hour'] if v != '']
    month_vals = [int(v) for v in labeled['report_month'] if v != '']
    unit_ok = bool(len(hour_vals) > 0 and min(hour_vals) >= 0 and max(hour_vals) <= 23 and min(month_vals) >= 1 and max(month_vals) <= 12)
    checks.append({
        'check': 'derived report hour and month unit frame',
        'kind': 'unit',
        'observed': 'report hour range ' + repr([min(hour_vals) if hour_vals else None, max(hour_vals) if hour_vals else None]) + ' on ' + str(len(hour_vals)) + ' rows; report month range ' + repr([min(month_vals) if month_vals else None, max(month_vals) if month_vals else None]) + ' on ' + str(len(month_vals)) + ' rows',
        'expected': 'report hour is an integer clock hour from zero through 23 and report month is an integer calendar month from one through 12; blanks stay blank',
        'passed': unit_ok,
    })
    if not unit_ok:
        raise AssertionError('Derived time fields outside their unit frames: ' + repr([min(hour_vals) if hour_vals else None, max(hour_vals) if hour_vals else None]) + ' ' + repr([min(month_vals) if month_vals else None, max(month_vals) if month_vals else None]))
    for split_name, rel in (('train', 'public/train.csv'), ('eval', 'public/eval.csv'), ('holdout', 'private/holdout.csv')):
        part = labeled.loc[labeled['_split'] == split_name].copy()
        part = part.sort_values([TIME_COL, ID_COL], kind='mergesort')
        out = part[OUT_COLUMNS].copy()
        out[TARGET] = out[TARGET].astype(int)
        out['report_month'] = out['report_month'].map(_int_or_blank)
        out['report_hour'] = out['report_hour'].map(_int_or_blank)
        for c in FEATURES:
            if c not in ('report_month', 'report_hour'):
                out[c] = out[c].fillna('').astype(str)
        out.to_csv(output / rel, index=False, na_rep='')
    for rel in ('public/train.csv', 'public/eval.csv', 'private/holdout.csv'):
        p = output / rel
        size = p.stat().st_size
        header = list(pd.read_csv(p, nrows=0).columns)
        size_ok = bool(size > 0)
        header_ok = bool(header == OUT_COLUMNS)
        checks.append({
            'check': 'output file ' + rel,
            'observed': str(size) + ' bytes with columns ' + repr(header),
            'expected': 'nonempty CSV whose header exactly equals ' + repr(OUT_COLUMNS),
            'passed': bool(size_ok and header_ok),
        })
        if not size_ok:
            raise AssertionError('Empty output file: ' + rel)
        if not header_ok:
            raise AssertionError('Unexpected header for ' + rel + ': observed ' + repr(header) + ' expected ' + repr(OUT_COLUMNS))
    return checks
