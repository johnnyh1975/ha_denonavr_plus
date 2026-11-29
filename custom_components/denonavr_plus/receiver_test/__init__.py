"""The receiver test in Home Assistant: one flow, two parts, their results.

- flow.py: the sequence in the options and in the repair (start page, the
  capability check, the quiet and the audible command test, one result);
- capability_results.py: running the capability check, keeping its result,
  the repair and the notification that ask for it;
- command_results.py: running the command test and keeping its result.

The checks themselves, free of Home Assistant, are avr/capability_check.py
and avr/command_test.py.
"""
