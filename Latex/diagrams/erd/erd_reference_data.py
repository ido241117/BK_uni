"""ERD 1 (Chen notation): reference data.

Usage: python erd_reference_data.py <output dir>  -> erd-reference-data.svg
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chen import *

# ---------------- groups
G('Curriculum', -340, 40, 2060, 1290)
G('Course catalogue', 380, 1360, 2060, 1950)

# ---------------- entities
E('CURRICULUM', 900, 330)
E('SPECIALIZATION', 0, 330, weak=True)
E('KNOWLEDGE_BLOCK', 1750, 330, weak=True)
E('ELECTIVE_GROUP', 0, 950)
E('CURRICULUM_COURSE', 900, 950, weak=True)
E('COURSE', 900, 1650)
E('COURSE_OUTLINE', 1750, 1650, weak=True)

# ---------------- relationships
R('HAS_SPECIALIZATION', 450, 330, ident=True)
R('HAS_BLOCK', 1330, 330, ident=True)
R('HAS_GROUP', 450, 650)
R('NARROWS_FOR', 0, 650)
R('SUBGROUP_OF', 0, 1190)
R('IN_CURRICULUM', 900, 650, ident=True)
R('INCLUDES', 450, 950)
R('CLASSIFIES', 1330, 700)
R('RELATES_TO', 1480, 975)
R('OF_COURSE', 900, 1220, ident=True)
R('VERSION_OF', 1330, 1560, ident=True)
R('MENTIONS', 1330, 1760)

# ---------------- links (entity, relationship, cardinality, total participation?)
L('CURRICULUM', 'HAS_SPECIALIZATION', '1')
L('SPECIALIZATION', 'HAS_SPECIALIZATION', 'N', double=True)
L('CURRICULUM', 'HAS_BLOCK', '1')
L('KNOWLEDGE_BLOCK', 'HAS_BLOCK', 'N', double=True)
L('CURRICULUM', 'HAS_GROUP', '1')
L('ELECTIVE_GROUP', 'HAS_GROUP', 'N', double=True)
L('ELECTIVE_GROUP', 'NARROWS_FOR', 'N')
L('SPECIALIZATION', 'NARROWS_FOR', '1')
L('ELECTIVE_GROUP', 'SUBGROUP_OF', '1', role='Parent', wps=[(-75, 1075)])
L('ELECTIVE_GROUP', 'SUBGROUP_OF', 'N', role='Subgroup', wps=[(75, 1075)])
L('CURRICULUM', 'IN_CURRICULUM', '1', double=True)
L('CURRICULUM_COURSE', 'IN_CURRICULUM', 'N', double=True)
L('COURSE', 'OF_COURSE', '1')
L('CURRICULUM_COURSE', 'OF_COURSE', 'N', double=True)
L('ELECTIVE_GROUP', 'INCLUDES', 'M')
L('CURRICULUM_COURSE', 'INCLUDES', 'N')
L('KNOWLEDGE_BLOCK', 'CLASSIFIES', 'M')
L('CURRICULUM_COURSE', 'CLASSIFIES', 'N')
L('CURRICULUM_COURSE', 'RELATES_TO', 'M', role='Course', wps=[(1180, 890)])
L('CURRICULUM_COURSE', 'RELATES_TO', 'N', role='Related_course', wps=[(1180, 1060)])
L('COURSE', 'VERSION_OF', '1')
L('COURSE_OUTLINE', 'VERSION_OF', 'N', double=True)
L('COURSE_OUTLINE', 'MENTIONS', 'M')
L('COURSE', 'MENTIONS', 'N')

# ---------------- attributes
ring('CURRICULUM', [('Id', 'key'), ('Code', 'key'), ('Name', 'n'), ('Cohort', 'n'), ('Duration_years', 'n'),
                    ('Specialization_required', 'n')], 200, 340, 175)
sc = A('CURRICULUM', 'Semester_credits', 1230, 520)
A(sc, 'Min', 1180, 600); A(sc, 'Max', 1400, 590)
ring('SPECIALIZATION', [('Code', 'pkey'), ('Name', 'n')], 215, 300, 125)
ring('KNOWLEDGE_BLOCK', [('Name', 'pkey'), ('Code', 'n'), ('Kind', 'derived')], 235, 330, 130)
ring('ELECTIVE_GROUP', [('Id', 'key'), ('Name', 'n'), ('Required_count', 'n'), ('Required_credits', 'n'),
                        ('Scope', 'n')], 135, 225, 165)
rc = A('CURRICULUM_COURSE', 'Recommended', 640, 1110)
A(rc, 'Year', 560, 1190); A(rc, 'Term', 730, 1200)
A('RELATES_TO', 'Type', 1700, 1060, 'multi')
ring('COURSE', [('Id', 'key'), ('Code', 'key'), ('Name', 'n'), ('Credits', 'n'), ('Offered_semester', 'multi')],
     115, 245, 175)
ring('COURSE_OUTLINE', [('Version', 'pkey'), ('Applies_from', 'n'), ('Content', 'n'), ('Content_hash', 'n')],
     -55, 55, 150)
A('MENTIONS', 'Type', 1330, 1890, 'multi')

TITLE = ''
W, H = 2480, 2130
if __name__ == '__main__':
    out = sys.argv[1]
    svg(os.path.join(out, 'erd-reference-data.svg'), W, H, TITLE)
