# Localized Launch Metric Check

Independent portfolio prototype inspired by the launch measurement work described in [Naïve's Growth Engineer Intern listing](https://www.ycombinator.com/companies/naive/jobs/cDWbl15-growth-engineer-intern). It is not a Naïve integration or a report about any company's instrumentation.

A translated landing page can appear to outperform a control if the draft counts clicks and the control counts completed reservations. This check compares two aggregate rows per locale and withholds the rate difference unless their event name, event revision, denominator definition and observation-window label all match and the denominator is nonzero.

## Run

Python 3.10+; no packages, network calls, credentials, service, or public analytics.

    python3 launch_check.py demo.json
    python3 -m unittest -v

The demo describes fictional library reservation pages. The en-US rows count the same outcome and show a descriptive change from 12% to 15% (+3 percentage points). The es-US draft counts a button click while its control counts confirmed reservations; the result is HOLD, and no change is computed. The report never pools locales. Exit codes: 0 means no locale held, 1 means at least one locale held, 2 means invalid or unreadable input.

The check assumes truthful metric labels. It does not inspect telemetry, collect visitor identities, operate any experiment, test attribution or independence, or establish statistical lift.
