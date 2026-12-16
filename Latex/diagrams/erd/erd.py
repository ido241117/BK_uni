"""ERD (Chen notation) of PODS: reference data and student data in one diagram.

COURSE sits in the middle: the curriculum is above-left, the course catalogue below-left,
and the student data to the right, with the relationships to COURSE fanned out around it.
Black and white, no group frames; the SVG is cropped to its content.

Usage: python erd.py <output dir>  -> erd.svg, erd.drawio
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chen import *

# ================================================================ entities
# reference data
E('CURRICULUM', 800, 330)
E('SPECIALIZATION', 1600, 330, weak=True)
E('KNOWLEDGE_BLOCK', 0, 330, weak=True)
E('ELECTIVE_GROUP', 1600, 950)
E('CURRICULUM_COURSE', 800, 950, weak=True)
E('COURSE', 1700, 1750)
E('COURSE_OUTLINE', 550, 2150, weak=True)
# student data
E('USER', 2570, 100)
E('STUDENT', 2570, 450)
E('COURSE_RESULT', 2250, 950, weak=True)
E('SCENARIO', 2900, 1350)
E('ASSUMPTION', 2900, 1920, weak=True)
E('PLAN', 3750, 1350, weak=True)

# ================================================================ relationships
# reference data
R('HAS_SPECIALIZATION', 1200, 330, ident=True)
R('HAS_BLOCK', 400, 330, ident=True)
R('HAS_GROUP', 1200, 650)
R('NARROWS_FOR', 1600, 650)
R('SUBGROUP_OF', 1600, 1190)
R('IN_CURRICULUM', 800, 650, ident=True)
R('INCLUDES', 1200, 950)
R('CLASSIFIES', 400, 700)
R('RELATES_TO', 250, 975)
R('OF_COURSE', 800, 1300, ident=True)
R('VERSION_OF', 1150, 1900, ident=True)
R('MENTIONS', 1150, 2250)
# student data
R('FOLLOWS', 2150, 110)
R('TARGETS', 2150, 330)
R('RECORDS', 2250, 680, ident=True)
R('FOR_COURSE', 2050, 1400, ident=True)
R('HAS_PLAN', 3750, 450, ident=True)
R('SCHEDULES', 2350, 2200)
R('OWNS_SCENARIO', 2900, 900)
R('CREATED_FROM', 3350, 1350)
R('HAS_ASSUMPTION', 2900, 1660, ident=True)
R('ABOUT', 2300, 2020, ident=True)
R('PINS', 2250, 1530)
R('WANTS', 2350, 1760)

# ================================================================ links
# curriculum
L('CURRICULUM', 'HAS_SPECIALIZATION', '1')
L('SPECIALIZATION', 'HAS_SPECIALIZATION', 'N', double=True)
L('CURRICULUM', 'HAS_BLOCK', '1')
L('KNOWLEDGE_BLOCK', 'HAS_BLOCK', 'N', double=True)
L('CURRICULUM', 'HAS_GROUP', '1')
L('ELECTIVE_GROUP', 'HAS_GROUP', 'N', double=True)
L('ELECTIVE_GROUP', 'NARROWS_FOR', 'N')
L('SPECIALIZATION', 'NARROWS_FOR', '1')
L('ELECTIVE_GROUP', 'SUBGROUP_OF', '1', role='Parent', wps=[(1700, 1060)])
L('ELECTIVE_GROUP', 'SUBGROUP_OF', 'N', role='Subgroup', wps=[(1500, 1060)])
L('CURRICULUM', 'IN_CURRICULUM', '1', double=True)
L('CURRICULUM_COURSE', 'IN_CURRICULUM', 'N', double=True)
L('CURRICULUM_COURSE', 'OF_COURSE', 'N', double=True)
L('COURSE', 'OF_COURSE', '1')
L('ELECTIVE_GROUP', 'INCLUDES', 'M')
L('CURRICULUM_COURSE', 'INCLUDES', 'N')
L('KNOWLEDGE_BLOCK', 'CLASSIFIES', 'M')
L('CURRICULUM_COURSE', 'CLASSIFIES', 'N')
L('CURRICULUM_COURSE', 'RELATES_TO', 'M', role='Course', wps=[(520, 890)])
L('CURRICULUM_COURSE', 'RELATES_TO', 'N', role='Related_course', wps=[(520, 1060)])
# course catalogue
L('COURSE', 'VERSION_OF', '1')
L('COURSE_OUTLINE', 'VERSION_OF', 'N', double=True)
L('COURSE_OUTLINE', 'MENTIONS', 'M')
L('COURSE', 'MENTIONS', 'N')
# account and profile
L('STUDENT', 'FOLLOWS', 'N', double=True)
L('CURRICULUM', 'FOLLOWS', '1', wps=[(800, 110)])
L('STUDENT', 'TARGETS', 'N')
L('SPECIALIZATION', 'TARGETS', '1')
# academic progress
L('STUDENT', 'RECORDS', '1')
L('COURSE_RESULT', 'RECORDS', 'N', double=True)
L('COURSE_RESULT', 'FOR_COURSE', 'N', double=True)
L('COURSE', 'FOR_COURSE', '1')
# plans
L('STUDENT', 'HAS_PLAN', '1')
L('PLAN', 'HAS_PLAN', 'N', double=True)
L('PLAN', 'SCHEDULES', 'M', double=True, wps=[(3750, 2200)])
L('COURSE', 'SCHEDULES', 'N')
# roadmap planning
L('STUDENT', 'OWNS_SCENARIO', '1')
L('SCENARIO', 'OWNS_SCENARIO', 'N', double=True)
L('PLAN', 'CREATED_FROM', '1', double=True)
L('SCENARIO', 'CREATED_FROM', '1')
L('SCENARIO', 'HAS_ASSUMPTION', '1')
L('ASSUMPTION', 'HAS_ASSUMPTION', 'N', double=True)
L('ASSUMPTION', 'ABOUT', 'N', double=True)
L('COURSE', 'ABOUT', '1')
L('SCENARIO', 'PINS', 'M')
L('COURSE', 'PINS', 'N')
L('SCENARIO', 'WANTS', 'M')
L('COURSE', 'WANTS', 'N')

# IS-A: USER -> STUDENT (one subclass, defined by Role)
edges.append(dict(a='USER', b='STUDENT', double=False, labels=[], wps=[]))
T('∪', 2570, 287, size=26)
T("Role = 'student'", 2595, 285, size=14, italic=True, anchor='start')

# ================================================================ attributes
# curriculum (the top centre is left free for FOLLOWS)
ring('CURRICULUM', [('Code', 'key'), ('Name', 'n'), ('Cohort', 'n')], 202, 252, 175)
ring('CURRICULUM', [('Duration_years', 'n'), ('Specialization_required', 'n')], 292, 330, 175)
sc = A('CURRICULUM', 'Semester_credits', 560, 500)
A(sc, 'Min', 480, 585); A(sc, 'Max', 655, 590)
ring('SPECIALIZATION', [('Code', 'pkey'), ('Name', 'n')], 240, 325, 125)
ring('KNOWLEDGE_BLOCK', [('Name', 'pkey'), ('Code', 'n'), ('Kind', 'derived')], 210, 305, 130)
ring('ELECTIVE_GROUP', [('Id', 'key'), ('Name', 'n'), ('Required_count', 'n'), ('Required_credits', 'n'),
                        ('Scope', 'n')], -45, 45, 165)
rc = A('CURRICULUM_COURSE', 'Recommended', 1060, 1110)
A(rc, 'Year', 1140, 1190); A(rc, 'Term', 970, 1200)
A('RELATES_TO', 'Type', 40, 1060, 'multi')
# course catalogue (attributes of COURSE in the gap below it)
A('COURSE', 'Offered_semester', 1540, 1980, 'multi')
A('COURSE', 'Credits', 1660, 2040)
A('COURSE', 'Name', 1770, 2030)
A('COURSE', 'Code', 1870, 1970, 'key')
ring('COURSE_OUTLINE', [('Version', 'pkey'), ('Applies_from', 'n'), ('Content', 'n')], 130, 230, 130)
A('MENTIONS', 'Type', 1150, 2370, 'multi')
# account and profile
ring('USER', [('Email', 'key'), ('Password', 'n'), ('Role', 'n'), ('Created_at', 'n')], -62, 62, 120)
A('STUDENT', 'Current_semester', 2570, 580)
# academic progress
ring('COURSE_RESULT', [('Status', 'n'), ('Score', 'n'), ('Letter_grade', 'n')], 135, 225, 135)
# plans
ring('PLAN', [('Name', 'pkey'), ('Is_baseline', 'n'), ('Created_at', 'n')], -55, 55, 125)
A('SCHEDULES', 'Semester', 2350, 2310)
# roadmap planning
ring('SCENARIO', [('Id', 'key'), ('Max_semester_credits', 'n'), ('Target_semester_credits', 'n')], 185, 240, 240)
ring('SCENARIO', [('Graduation_deadline', 'n'), ('Summer_semester', 'multi'), ('Off_semester', 'multi'),
                  ('Priority', 'multi')], 302, 350, 250)
ring('ASSUMPTION', [('Kind', 'pkey'), ('Semester', 'pkey')], -25, 25, 120)
A('PINS', 'Semester', 2250, 1440)

# ================================================================ constraints the notation cannot draw
NOTES = [
    'Same curriculum: NARROWS_FOR, SUBGROUP_OF, CLASSIFIES, INCLUDES and RELATES_TO link only items of one CURRICULUM;',
    '   the SPECIALIZATION a STUDENT TARGETS belongs to the CURRICULUM the STUDENT FOLLOWS. SUBGROUP_OF has two levels only.',
    'Each STUDENT has at most one PLAN with Is_baseline = true.',
    'Each SCENARIO is either the current scenario of its STUDENT (no CREATED_FROM, at most one per STUDENT)',
    '   or was CREATED_FROM by exactly one PLAN of the same STUDENT.',
    'Semester of ASSUMPTION is empty for kinds that do not name a semester; an empty Semester counts as one value of the partial key.',
]
for i, s in enumerate(NOTES):
    T(s, 2500, 2300 + 30 * i, size=15, italic=True, anchor='start')

if __name__ == '__main__':
    svg(os.path.join(sys.argv[1], 'erd.svg'))
    drawio(os.path.join(sys.argv[1], 'erd.drawio'))
