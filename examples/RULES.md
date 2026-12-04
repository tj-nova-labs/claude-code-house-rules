# House rules

One file, many sections. `rule_router.py` delivers a section when the user's prompt matches its
triggers (case-insensitive regex), at most once per session. Keep sections short and concrete:
what to do, where things are, and the incident that taught you the rule.

## Core
<!-- triggers: @session-start -->
- Say "done" only with evidence you just produced: exit code, HTTP status, test output, file size.
- Not verified yet? Say "not verified yet". Unsure? Say "unsure, checking".
- Clean up what you created (temp files, background processes, test data) before you finish.

## Deploys
<!-- triggers: deploy|release|ship it|rollback|publish the site -->
- Deploy only through `scripts/deploy.sh`; it runs the pre-flight checks and keeps a rollback point.
- After deploying, open the live URL and check the status code and one piece of new content.

## Database migrations
<!-- triggers: migration|migrate|alter table|schema change -->
- Write the down-migration first and run it against a copy before touching production.

## Waiting for things
<!-- triggers: wait for|poll|until it|keep checking|monitor -->
- Never wait in a foreground loop. Run the job with run_in_background and continue; you are notified when it ends.
- Any retry loop needs a maximum number of attempts.

## Secrets
<!-- triggers: api key|token|password|secret|credential|\.env -->
- Read secrets from the environment or the system keychain into a variable; never print them, never commit them.
- Before any `git push` to a public remote, run `gitleaks git .` and read the result.
