# CyberCareers BD — LinkedIn discovery diagnosis and patch

Patch identifier: **5.4.2-li1**  
Checked: **30 November 2026 (Bangladesh time)**

## Main finding

The collector deliberately excludes direct LinkedIn scraping. Its LinkedIn
search links are manual navigation shortcuts. LinkedIn records can enter the
database through subscribed job-alert emails, the optional Brave search index,
suitable custom RSS feeds, or previously saved records. Running the collector
more frequently does not turn a manual search link into an ingestion source.

The exact `SOC & Cyber Defense` source in the live repository is marked
`mode: restricted` and described as a manual search shortcut. In
`collector/collect.py`, `CompliantFetcher.is_official_allowed()` rejects
`linkedin.com` and its subdomains. The frontend reads the collected snapshot;
it does not enumerate the search results on LinkedIn.

## What was verified

| Check | Result |
| --- | --- |
| Supplied LinkedIn job 4496065445 | Senior Cybersecurity Engineer, US-Bangla Airlines Ltd., Dhaka; listing states application deadline 6 December 2026. |
| Supplied LinkedIn job 4492400619 | Data Protection and Cybersecurity Expert, Riseup Labs, Dhaka/Uttara. |
| Existing relevance and vacancy checks | Both supplied titles and individual posting URLs pass. |
| Relevant live files versus uploaded ZIP | `index.html`, `app.js`, `collector/collect.py`, `collector/email_alerts.py`, `collector/search_apis.py`, `collector/telemetry.py`, and `collector/vacancy.py` matched when inspected. |
| Live source directory | LinkedIn shortcuts are restricted/manual. Neither employer has a source entry. |
| Live custom feeds | `data/custom_feeds.json` was an empty list. |
| Latest public workflow inspected | Run 46456805385 completed successfully, including collection and deployment. Success does not establish complete or healthy coverage of every source. |
| Deployment workflow | The live workflow is newer than the workflow in the supplied repair ZIP. This patch does not contain or replace a workflow. |

The encrypted job database, per-job rejection history, actual mailbox/API
credentials, and their latest private source outcomes were not available. It
would therefore be incorrect to claim that the live deployment has no API key,
that a particular email was received, or that these exact records were lost
through the parser defect described below.

## Confirmed code defect and repair

When a job-alert link is labelled `View job`, `Apply now`, or a raw URL, the
email parser searches nearby text for an occupational title. Its separate
fallback vocabulary omitted `expert`. As a result, the Riseup title disappeared
from synthetic plain-text and generic-link HTML alerts, while the Engineer
title was retained. Descriptive HTML anchors that contain the full title did
not have this defect.

The patch reuses `collector.vacancy.has_role_title()` for this fallback. The
existing cybersecurity relevance, vacancy-evidence, and geography checks still
decide which recovered records are accepted.

Previously read emails may already have been acknowledged by the old parser.
The patched mailbox checkpoint therefore stores `parser_version: 2`. A legacy
checkpoint causes one bounded replay of matching messages inside the existing
lookback window. Subsequent scans resume normal UID skipping. The default
lookback is 21 days and the default limit is 500 messages per run; existing
overrides still apply. The replay does not invent a new publication date or
make an old observation current, and it reads messages without marking them as
read. Replayed records pass through the existing canonical deduplication logic.

The frontend now says **configured** instead of **connected** for credential
presence, and shows the actual reported provider state beside its message.
Having a secret configured is not proof of a successful API or mailbox request.
The app script URL receives a cache suffix so the revised labels load after
deployment.

## Files in this patch

| File | Purpose |
| --- | --- |
| `collector/email_alerts.py` | Shared role-title fallback and bounded upgrade replay. |
| `app.js` | Accurate configuration labels and visible provider outcomes. |
| `index.html` | App script cache suffix `5.4.2-li1`. |
| `tests/test_linkedin_alert_regression.py` | Regressions for both supplied titles, metadata separation, false-positive rejection, and replay. |
| `docs/LINKEDIN_DISCOVERY_FIX.md` | Diagnosis, installation, and configuration instructions. |
| `LINKEDIN_FIX.patch` | Optional unified diff for reviewing/applying the four code/test changes. |

This is an overlay patch for the existing project. It contains no workflow,
vault, user configuration, credentials, source database, or collected jobs.

## Install

1. Extract the patch ZIP into a temporary folder.
2. Copy the four code/test files listed above into their matching paths in the
   repository. Keep the `collector/` and `tests/` directory names. The document
   can also be copied into `docs/`.
3. Commit the changes together. Your existing workflow already watches changes
   to the collector, frontend, and tests, so it will run on a push to its
   configured branch.
4. Open **Actions → Collect, encrypt & publish** and confirm that the new run
   completes. If running it manually, leave collection enabled.
5. Open the dashboard and inspect **LinkedIn discovery** and **Source health**.

For a local Git checkout, the optional diff can be applied instead of copying
the replacement files. Run `git apply --check` with the path to
`LINKEDIN_FIX.patch`, then `git apply` with the same path. This checks that the
surrounding code still matches before making changes. Use one installation
method, not both.

Preserve your current `.github/workflows/pages.yml`, `config.js`, `config/`,
`data/`, `encrypted/`, and existing repository secrets. In particular, avoid
replacing the newer live workflow with the older one from the original repair
archive.

## Enable automatic LinkedIn discovery

The code repair alone does not supply an upstream LinkedIn feed. At least one
appropriate discovery input must provide the posting.

### A. Subscribed LinkedIn job-alert email

Create separate Bangladesh job alerts for useful searches, for example:
`cybersecurity`, `information security`, `SOC`, `cyber defense`,
`security engineer`, and `data protection`. Choose **daily email** delivery.
The mailbox the collector reads must actually receive those LinkedIn alerts.
LinkedIn supports daily or weekly delivery; an hourly collector cannot make
the upstream emails arrive hourly.

In the repository, open **Settings → Secrets and variables → Actions**.

| Setting | Type | Value |
| --- | --- | --- |
| `ALERT_IMAP_USER` | Repository secret | Address of the mailbox receiving the alerts. |
| `ALERT_IMAP_PASSWORD` | Repository secret | Credential accepted by that mailbox's IMAP service; for supported Gmail accounts, an app password. |
| `ALERT_IMAP_HOST` | Repository variable | Mail provider's IMAP hostname; default is `imap.gmail.com`. |
| `ALERT_IMAP_FOLDER` | Repository variable | Folder containing the alerts; default is `INBOX`. |

The existing workflow already passes these values to the collector. Gmail app
passwords require 2-Step Verification, and some organizational or protected
accounts do not offer them. The current collector uses IMAP password login;
configure a mailbox that supports its authentication method.

After configuring it, run collection and check **Job-alert mailbox** in source
health. An IMAP error indicates a connection/authentication/folder problem;
zero accepted jobs with a successful check means the messages did not yield
eligible records in that run. Look at the email count, pending backlog, and
unresolved-location count.

### B. Optional Brave search index

Set repository secret `BRAVE_API_KEY` for an existing suitable API account.
The search module already has 26 query families including cybersecurity,
information security, SOC analyst, and security engineer.

The default settings allow two queries and two total requests per run, with up
to two pages per query and a 1,500-request application monthly cap. With hourly
successful scans, 26 families take at least 13 runs for one sweep. Deeper pages
resume when that query family is revisited. Provider errors, quotas, and index
coverage can cause additional gaps. These are defaults, not a statement of the
live repository's configured values or a provider pricing promise.

Increasing only `BRAVE_QUERIES_PER_RUN` will not override
`BRAVE_MAX_REQUESTS_PER_RUN` or the monthly cap. Review them together against
your provider account. No budget or paid service is changed by this patch.

`data/search_queries.json` supplies clickable frontend search links.
Automatic Brave queries come from `BRAVE_QUERIES` in
`collector/search_apis.py`; adding a discovery link alone does not add an API
query.

### C. Official employer coverage

Riseup Labs publishes an official **Cybersecurity Expert** opening at
https://riseuplabs.com/jobs/cybersecurity-expert/ and lists it on
https://riseuplabs.com/jobs/. Its duties closely match the supplied LinkedIn
role, but a shared requisition ID was not verified. Adding the official careers
page to the employer source directory would provide an additional discovery
route through the existing employer collector, subject to access and parser
results. This patch does not modify the source directory.

US-Bangla's official careers page is https://usbair.com/career. Its retrieved
openings section showed a JavaScript loading placeholder; the exact Senior
Cybersecurity Engineer posting was not verified on that employer page.

## Validation

- Before the title fix: two new fixtures failed because the Expert role was
  dropped from plain-text and generic-link HTML alerts.
- Before checkpoint migration: two recovery fixtures failed because legacy
  processed-message state prevented reconsidering the dropped alert.
- After both changes: **36 focused email tests passed**.
- Full supplied Python suite plus the new regressions: **379 passed in 6.00 s**.
- JavaScript syntax and direct coverage-rendering checks passed for configured
  credentials with an error, partial coverage, and unconfigured sources.

All regression mailboxes and message bodies were synthetic. No real mailbox
was accessed, no live job dataset was changed, and the patch was not deployed.

## Sources checked

- Project source directory: https://github.com/khandakerashik/cybercareers/blob/main/data/sources.json
- Collector policy: https://github.com/khandakerashik/cybercareers/blob/main/collector/collect.py
- Search implementation: https://github.com/khandakerashik/cybercareers/blob/main/collector/search_apis.py
- Inspected workflow run: https://github.com/khandakerashik/cybercareers/actions/runs/46456805385
- US-Bangla LinkedIn listing: https://bd.linkedin.com/jobs/view/senior-cybersecurity-engineer-at-us-bangla-airlines-ltd-4496065445
- Riseup LinkedIn listing: https://bd.linkedin.com/jobs/view/data-protection-and-cybersecurity-expert-at-riseup-labs-4492400619
- LinkedIn job alerts: https://www.linkedin.com/help/linkedin/answer/a511279
- GitHub repository secrets: https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets
- Gmail app passwords: https://support.google.com/accounts/answer/185833
