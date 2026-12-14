"""Drive the real browser against local Docker or an owner-authorized hosted URL.

Uses bundled Cannes 2022, downloads its measured results, then uploads those same
film IDs/titles as a slate and scores/optimizes again. Never invents film metadata.
Needs development-only Playwright and an installed Chromium browser.
"""
import argparse
import csv
import io
import json
from pathlib import Path
import time
from urllib.parse import urlsplit
from typing import Any

from playwright.sync_api import sync_playwright


def run(url, output, browser_executable=None, startup_timeout_seconds=600):
    parts = urlsplit(url)
    if parts.scheme not in ['http', 'https'] or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
        raise ValueError('Provide a plain HTTP(S) app URL without embedded credentials.')
    output.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    result: dict[str, Any] = {'url': url, 'status': 'FAIL', 'checks': [], 'javascript_errors': []}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, **({'executable_path': browser_executable} if browser_executable else {}))
        page = browser.new_page(viewport={'width': 1440, 'height': 1050}, device_scale_factor=1)
        page.on('pageerror', lambda error: result['javascript_errors'].append(str(error)))
        try:
            page.goto(url, wait_until='domcontentloaded', timeout=120000)
            ui = page
            if parts.hostname.endswith('.streamlit.app'):
                # Community Cloud wraps the running app in a same-origin iframe.
                page.locator('iframe[src*="/~/+/"]').wait_for(timeout=120000)
                ui = page.frame_locator('iframe[src*="/~/+/"]')
            ui.get_by_role('combobox', name='Festival', exact=True).click(timeout=startup_timeout_seconds * 1000)
            result['startup_controls_ready_seconds'] = round(time.monotonic() - start, 2)
            ui.get_by_role('option', name='Cannes', exact=True).click()
            year = ui.get_by_role('combobox', name='Festival year', exact=True)
            if year.input_value() != '2022':
                year.click()
                ui.get_by_role('option', name='2022', exact=True).click()
            ui.get_by_role('button', name='Generate film forecasts', exact=True).click()
            ui.get_by_role('heading', name='2. Set your acquisition requirements', exact=True).wait_for(timeout=240000)
            ui.get_by_text('Review all film predictions and coverage', exact=True).click()
            with page.expect_download() as download:
                ui.get_by_role('button', name='Download predictions', exact=True).click()
            predictions = output / 'predictions.csv'
            download.value.save_as(str(predictions))
            rows = list(csv.DictReader(predictions.open(encoding='utf-8-sig', newline='')))
            assert len(rows) == 21 and sum(row['all_three_scored'].lower() == 'true' for row in rows) == 20
            result['checks'].append('Included Cannes: 21 retained, 20 fully scored from real predictions')
            assert ui.get_by_text('Preparation and model verification logs', exact=True).count() == 0
            assert ui.get_by_role('combobox', name='Budget price basis', exact=True).count() == 0
            assert ui.get_by_text('Advanced customization', exact=True).count() == 1
            result['checks'].append('On-page logs and price-basis selector absent; one Advanced customization section available')
            assert ui.get_by_role('textbox', name='Describe the acquisition brief', exact=True).count() == 0
            ui.get_by_role('spinbutton', name='Target gross-based ROI (%)', exact=True).fill('25')
            ui.get_by_role('button', name='Find optimal slate', exact=True).click()
            ui.get_by_role('heading', name='Compare your scenarios', exact=True).wait_for(timeout=120000)
            for title in ['Triangle of Sadness', 'Stars at Noon', 'Forever Young']:
                ui.get_by_role('heading', name=title, exact=True).wait_for()
            assert ui.get_by_text('Box-office forecast', exact=True).count() == 3
            with page.expect_download() as selected_download:
                ui.get_by_role('button', name='Download selected slate', exact=True).click()
            selected_csv = output / 'selected-slate.csv'
            selected_download.value.save_as(str(selected_csv))
            chosen = list(csv.DictReader(selected_csv.open(encoding='utf-8-sig', newline='')))
            gross = sum(float(film['predicted_box_office_2025_usd']) for film in chosen)
            spend = sum(float(film['acquisition_high_2025_usd']) for film in chosen)
            roi = 100*(gross-spend)/spend
            assert ui.get_by_text(f'{roi:+.1f}%', exact=True).count() == 1
            target_limit = gross/1.25
            assert ui.get_by_text(f'${target_limit:,.0f} on acquisitions', exact=False).count() >= 1
            result['gross_based_return'] = dict(forecast_box_office=gross, assumed_acquisition=spend,
                                                roi_percent=roi, target_percent=25., target_acquisition_limit=target_limit)
            result['checks'].append('Manual controls only; displayed gross-based ROI and 25% target spending match downloaded selected films')
            ui.get_by_text('Box-office forecast', exact=True).first.evaluate('(e) => e.scrollIntoView({block: "center"})')
            page.screenshot(path=str(output / 'included-recommendation.png'))
            result['checks'].append('Included Cannes: expected default three-film recommendation rendered')

            # Exercise upload using only IDs, titles, and the already chosen festival/year.
            uploaded = io.StringIO(newline='')
            writer = csv.DictWriter(uploaded, fieldnames=['imdb_id', 'title', 'festival', 'year'])
            writer.writeheader()
            writer.writerows({key: row[key] for key in ['imdb_id', 'title', 'festival', 'year']} for row in rows)
            ui.get_by_text('Upload a slate', exact=True).click()
            ui.locator('input[type=file]').set_input_files({'name': 'cannes-2022.csv', 'mimeType': 'text/csv',
                                                            'buffer': uploaded.getvalue().encode('utf-8')})
            ui.get_by_role('button', name='Generate film forecasts', exact=True).click()
            ui.get_by_role('heading', name='2. Set your acquisition requirements', exact=True).wait_for(timeout=240000)
            ui.get_by_role('button', name='Find optimal slate', exact=True).click()
            ui.get_by_role('heading', name='Compare your scenarios', exact=True).wait_for(timeout=120000)
            for title in ['Triangle of Sadness', 'Stars at Noon', 'Forever Young']:
                ui.get_by_role('heading', name=title, exact=True).wait_for()
            assert ui.get_by_text('Box-office forecast', exact=True).count() == 3
            result['checks'].append('Uploaded Cannes IDs: real scoring and expected default optimization rendered')
            page.set_viewport_size({'width': 390, 'height': 844})
            ui.get_by_role('heading', name='Hard requirements', exact=True).scroll_into_view_if_needed()
            page.screenshot(path=str(output / 'mobile-requirements.png'))
            assert ui.locator('html').evaluate('(element) => element.scrollWidth <= window.innerWidth + 1')
            assert not result['javascript_errors'], result['javascript_errors']
            result['checks'].append('Mobile 390x844: no page overflow; no JavaScript errors')
            result['status'] = 'PASS'
        except Exception as exc:
            result['error'] = str(exc)
            page.screenshot(path=str(output / 'failure.png'), full_page=True)
            raise
        finally:
            result['elapsed_seconds'] = round(time.monotonic() - start, 2)
            (output / 'report.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
            print(json.dumps(result, indent=2), flush=True)
            browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', required=True)
    parser.add_argument('--output', type=Path, default=Path('app/validation_runs/hosted'))
    parser.add_argument('--browser-executable')
    parser.add_argument('--startup-timeout-seconds', type=int, default=600,
                        help='Allow a free host to complete cold dependency installation before the first controls appear.')
    args = parser.parse_args()
    run(args.url, args.output, args.browser_executable, args.startup_timeout_seconds)
