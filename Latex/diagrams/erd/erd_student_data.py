"""ERD 2 (Chen notation): student data. Grey entities with a dashed border belong to ERD 1.

Usage: python erd_student_data.py <output dir>  -> erd-student-data.svg
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chen import *

BAR_Y = 1900   # COURSE bar at the bottom

# ---------------- groups
G('Account and profile', 650, 40, 1250, 770)
G('Academic progress', -80, 470, 560, 800)
G('Roadmap planning', 380, 950, 1560, 1790)
G('Plans', 1590, 450, 2130, 1400)

# ---------------- entities
E('USER', 1000, 250)
E('STUDENT', 1000, 650)
E('COURSE_RESULT', 250, 650, weak=True)
E('SCENARIO', 1000, 1150)
E('ASSUMPTION', 650, 1480, weak=True)
E('PLAN', 1750, 650, weak=True)
# from ERD 1
E('CURRICULUM', 1750, 190, ref=True)
E('SPECIALIZATION', 1750, 360, ref=True)
E('COURSE', 1000, BAR_Y, ref=True)
nodes['COURSE']['w'] = 2200

# ---------------- relationships
R('FOLLOWS', 1400, 260)
R('TARGETS', 1400, 410)
R('RECORDS', 620, 650, ident=True)
R('FOR_COURSE', 250, 1000, ident=True)
R('HAS_PLAN', 1380, 650, ident=True)
R('SCHEDULES', 1750, 1300)
R('OWNS_SCENARIO', 1000, 900)
R('CREATED_FROM', 1400, 960)
R('HAS_ASSUMPTION', 650, 1300, ident=True)
R('ABOUT', 650, 1680)
R('PINS', 950, 1650)
R('WANTS', 1250, 1650)

def to_bar(rel, card, role=None):
    """Connect COURSE (the horizontal bar) to a relationship with a vertical segment right below it."""
    x = nodes[rel]['x'] - OX
    L('COURSE', rel, card, role=role, wps=[(x, BAR_Y)])

# ---------------- links
L('STUDENT', 'FOLLOWS', 'N', double=True)
L('CURRICULUM', 'FOLLOWS', '1')
L('STUDENT', 'TARGETS', 'N')
L('SPECIALIZATION', 'TARGETS', '1')
L('STUDENT', 'RECORDS', '1')
L('COURSE_RESULT', 'RECORDS', 'N', double=True)
L('COURSE_RESULT', 'FOR_COURSE', 'N', double=True)
to_bar('FOR_COURSE', '1')
L('STUDENT', 'HAS_PLAN', '1')
L('PLAN', 'HAS_PLAN', 'N', double=True)
L('PLAN', 'SCHEDULES', 'M', double=True)
to_bar('SCHEDULES', 'N')
L('STUDENT', 'OWNS_SCENARIO', '1')
L('SCENARIO', 'OWNS_SCENARIO', 'N', double=True)
L('PLAN', 'CREATED_FROM', '1', double=True)
L('SCENARIO', 'CREATED_FROM', '1')
L('SCENARIO', 'HAS_ASSUMPTION', '1')
L('ASSUMPTION', 'HAS_ASSUMPTION', 'N', double=True)
L('ASSUMPTION', 'ABOUT', 'N', double=True)
to_bar('ABOUT', '1')
L('SCENARIO', 'PINS', 'M')
to_bar('PINS', 'N')
L('SCENARIO', 'WANTS', 'M')
to_bar('WANTS', 'N')

# IS-A: USER -> STUDENT (one subclass, determined by Role)
edges.append(dict(a='USER', b='STUDENT', double=False, labels=[], wps=[]))
T('∪', 1000, 462, size=30)
T("Role = 'student'", 1020, 460, size=14, italic=True, anchor='start')

# ---------------- attributes
ring('USER', [('Id', 'key'), ('Email', 'key'), ('Password_hash', 'n'), ('Role', 'n'), ('Created_at', 'n')],
     200, 340, 140)
A('STUDENT', 'Current_semester', 790, 560)
ring('COURSE_RESULT', [('Status', 'n'), ('Score', 'n'), ('Letter_grade', 'n')], 140, 220, 130)
ring('PLAN', [('Name', 'pkey'), ('Is_baseline', 'n'), ('Created_at', 'n')], -55, 55, 125)
A('SCHEDULES', 'Semester', 1960, 1300)
ring('SCENARIO', [('Id', 'key'), ('Max_semester_credits', 'n'), ('Target_semester_credits', 'n')], 195, 235, 220)
ring('SCENARIO', [('Graduation_deadline', 'n'), ('Summer_semester', 'multi'), ('Off_semester', 'multi'),
                  ('Priority', 'multi')], -5, 55, 210)
ring('ASSUMPTION', [('Kind', 'pkey'), ('Semester', 'pkey')], 150, 210, 120)
A('PINS', 'Semester', 860, 1760)

# ---------------- constraints that the notation cannot draw
T('Each STUDENT has at most one PLAN with Is_baseline = true.', -60, 2000, size=14, italic=True, anchor='start')
T('Each SCENARIO is either the current scenario (no CREATED_FROM, at most one per STUDENT) or belongs to exactly one PLAN.',
  -60, 2025, size=14, italic=True, anchor='start')

TITLE = ''
W, H = 2560, 2140
if __name__ == '__main__':
    out = sys.argv[1]
    svg(os.path.join(out, 'erd-student-data.svg'), W, H, TITLE)
