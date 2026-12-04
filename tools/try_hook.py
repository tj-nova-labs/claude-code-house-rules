#!/usr/bin/env python3
"""Try a PreToolUse Bash hook on a command without starting Claude Code.

  python3 tools/try_hook.py no_hang_guard "tail -f /var/log/app.log"
  python3 tools/try_hook.py regex_guard "grep -oE '.{0,80}(a|b).{0,80}' big.log"
"""
import json, os, subprocess, sys

if len(sys.argv) < 3:
    sys.exit(__doc__)
hook, cmd = sys.argv[1], sys.argv[2]
path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'hooks', hook if hook.endswith('.py') else hook + '.py')
event = {'hook_event_name': 'PreToolUse', 'session_id': 'try-hook', 'tool_name': 'Bash', 'tool_input': {'command': cmd}}
r = subprocess.run([sys.executable, path], input=json.dumps(event), capture_output=True, text=True)
out = (r.stdout or '').strip()
if not out:
    print('ALLOW  %s' % os.path.basename(path))
    sys.exit(0)
o = json.loads(out).get('hookSpecificOutput', {})
if o.get('permissionDecision') == 'deny':
    print('DENY   %s' % os.path.basename(path))
    print(o.get('permissionDecisionReason', ''))
    sys.exit(2)
print('NOTE   %s' % os.path.basename(path))
print(o.get('additionalContext', ''))
