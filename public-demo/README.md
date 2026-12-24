# MelSpace public demo

[한국어](https://melspace.vercel.app/?lang=ko) · [English](https://melspace.vercel.app/?lang=en)

The public app compares previously published counts and simulates grouping on a 24-sample example. Each download is a PNG drawn in the browser for the selected language, dataset and review budget. It never receives uploads or collects review sessions. The background is a concept illustration.

## Reproduce

From the repository root, run `node public-demo/build.cjs --check`. It checks seven budget settings against [the existing results](../results/channels/) and restricts the site folder to seven public files. To regenerate the summary after a reviewed result change, run `node public-demo/build.cjs` and repeat the check.

Serve or deploy **only** `public-demo/site/` as a static site. This project uses a separate direct Vercel deployment. A change to the research repository alone does not deploy the site. No package installation, tokens, private host files, individual telemetry traces, operator timings or server functions are needed.

The 99-alert comparison is primary. The AWS 45-alert comparison is secondary. Time limits use the cost of the longest-first queue's first 99 alerts for the selected overhead, stopping before the first overrun. These costs are hypothetical. The separate synthetic exercise is for explanation only.

[SMAP / MSL results](../research/replay/README.md) · [NAB AWS results](../research/channels/AWS_REVIEW.md)

## Independent release check

Release validation requires Node.js 18+ and Python 3.10+. Run all three commands at the repository root before publishing.

~~~sh
node public-demo/build.cjs --check
python public-demo/audit.py
python -m unittest discover -s public-demo
~~~

The build pins the four LF-normalized input snapshots before parsing. The Python check independently compares channel totals, AWS event sets, NASA paired counts and time costs against all seven rows. It reads the static assignment as JSON without executing it. An intentional change requires a reviewed snapshot update in both checks. These are release checks and do not monitor a live browser.
