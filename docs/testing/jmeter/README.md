# Load test of the live deployment (Apache JMeter)

`triage-load.jmx` signs in each virtual user once, then has each one repeatedly
open `/api/auth/me`, `/api/reports` and `/api/analytics` with 1 to 3 s of think
time. A warm-up request first wakes the free Render server and is left out of
the report. Settings are in `triage-load.properties`.

Not included on purpose: `/analyze` (spends the Gemini quota), GitHub filing
(creates real issues) and report creation (fills the live database).

## Run

Needs Java 8 or later and JMeter 5.6. Use a test account made on the live
site, not a real one. In PowerShell, keep the `-J...` arguments in quotes:

```powershell
cd docs\testing\jmeter
& "C:\path\to\apache-jmeter-5.6.3\bin\jmeter.bat" -n -t triage-load.jmx -q triage-load.properties `
  "-Jemail=loadtest@example.com" "-Jpassword=<test account password>" `
  -l "$HOME\Downloads\jmeter-results\run1.jtl" -e -o "$HOME\Downloads\jmeter-results\run1-report"
```

Open `run1-report\index.html`. The output folder must not exist yet; use
`run2`, `run3` for later runs. Change the load with `"-Jusers=20"`,
`"-Jrampup=40"`, `"-Jloops=10"`.

## Caution

Each sign-in uses about 64 MB of memory for argon2 (m=65536). The free Render
server has 512 MB, so keep the ramp-up at about 2 s per user and do not run
much more than 20 users against the live site.
