"""Evaluate the revised T18 V07 criterion using a completed collector summary and journal."""

import argparse
from datetime import datetime, timedelta
import json
from pathlib import Path


EVIDENCE = Path(__file__).resolve().parents[1] / 'evidence'


def check(report, journal):
    if not journal or journal[0].get('event') != 'start' or journal[-1].get('event') != 'end':
        raise ValueError('A complete observation with start and end events is required.')
    final = {k: v for k, v in journal[-1].items() if k != 'event'}
    if final != {k: v for k, v in report.items() if k != 'scheduled_reads'}:
        raise ValueError('The summary and journal end event disagree.')
    rows = [{k: v for k, v in event.items() if k != 'event'} for event in journal if event.get('event') == 'sample']
    if rows != report['scheduled_reads']:
        raise ValueError('The summary and journal samples disagree.')
    if (report['planned_minutes'], report['interval_seconds'], report['planned_reads'], len(rows)) != (120, 60, 121, 121):
        raise ValueError('Expected 121 one-minute slots spanning two hours.')
    origin = datetime.fromisoformat(report['start_utc'])
    if datetime.fromisoformat(report['finished_utc']) < origin + timedelta(hours=2):
        raise ValueError('The observation ended before the last scheduled minute.')
    for minute, row in enumerate(rows):
        start = origin + timedelta(minutes=minute)
        end = start + timedelta(minutes=1)
        if row['minute'] != minute or datetime.fromisoformat(row['scheduled_utc']) != start:
            raise ValueError(f'Unexpected schedule at minute {minute}.')
        if (row['result'], row.get('http_status'), row.get('vehicle_id'), row.get('receipt_count'),
                row.get('total_cents'), row.get('matches_fixture')) != ('ok', 200, 1, 3, 35999, True):
            raise ValueError(f'Unsuccessful or incorrect dashboard read at minute {minute}.')
        attempted = datetime.fromisoformat(row['attempted_utc'])
        sent = datetime.fromisoformat(row['observed_utc'])
        received = sent + timedelta(milliseconds=row['latency_ms'])
        if not (start <= attempted <= sent <= received < end):
            raise ValueError(f'Dashboard read outside its assigned slot at minute {minute}.')
    if (report['successful_fixture_reads'], report['failed_reads'], report['missing_reads']) != (121, 0, 0):
        raise ValueError('Recorded totals disagree with the per-slot findings.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('summary', nargs='?', type=Path, default=EVIDENCE / 'two-hour-local-availability-third.json')
    parser.add_argument('journal', nargs='?', type=Path, default=EVIDENCE / 'two-hour-local-availability-third-journal.jsonl')
    args = parser.parse_args()
    report = json.loads(args.summary.read_text(encoding='utf-8'))
    journal = [json.loads(line) for line in args.journal.read_text(encoding='utf-8').splitlines()]
    try:
        check(report, journal)
    except (KeyError, TypeError, ValueError) as error:
        parser.exit(1, f'V07 not passed: {error}\n')
    print('V07 Passed under the revised two-hour criterion: 121/121 correct in-slot dashboard reads.')
