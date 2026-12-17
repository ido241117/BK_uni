"""Domain model, class diagram 1: reference data (imported by the Admin in UC10-UC12, read by everyone).

Usage: python uml_reference_data.py <output dir>  -> class-diagram-reference-data.svg
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from uml import *

ENUM = '#ffffff'

# ---------- Curriculum
C('Curriculum', 480, 110, ['+ code: string', '+ name: string', '+ cohort: int', '+ duration in years: int',
                                      '+ min credits per semester: int', '+ max credits per semester: int',
                                      '+ specialization required: boolean'])
C('Specialization', 60, 130, ['+ code: string', '+ name: string'])
C('Knowledge block', 930, 130, ['+ name: string', '+ code: string', '+ /kind: BlockKind'])
C('Elective group', 60, 470, ['+ name: string', '+ required courses: int [0..1]', '+ required credits: int [0..1]',
                              '+ scope: GroupScope'], w=310)
C('Curriculum course', 480, 520, ['+ term: RecommendedTerm [0..1]'])
C('Course relation', 930, 520, ['+ kind: RelationKind'])
N('n1', 342, 640, ['{unique (curriculum, course)}'], to='Curriculum course')
N('n2', 930, 640, ['{both courses in one curriculum}'], to='Course relation')

# ---------- Course catalogue
C('Course', 450, 860, ['+ code: string', '+ name: string', '+ credits: int', '+ offered in: Semester [*]'], w=285)
C('Course outline', 930, 860, ['+ version: string', '+ effective from: Semester [0..1]', '+ content: document'])

# ---------- Data types
EY, ex, enums = 1140, 60, []
for name, stereo, vals in [('Semester', 'datatype', ['academic year: int', 'term: 1 | 2 | summer']),
                           ('RecommendedTerm', 'datatype', ['year of study: int', 'term: 1 | 2']),
                           ('BlockKind', 'enumeration', ['regular', 'graduation', 'graduation condition', 'specialization']),
                           ('GroupScope', 'enumeration', ['listed courses', 'any course']),
                           ('RelationKind', 'enumeration', ['prerequisite', 'prior', 'corequisite', 'recommended'])]:
    C(name, ex, EY, vals, stereo=stereo, fill=ENUM, w=218)
    enums.append(name)
    ex += 218 + 20

# ---------- Groups
G('Curriculum', ['Curriculum', 'Specialization', 'Knowledge block', 'Elective group',
                           'Curriculum course', 'Course relation', 'n1', 'n2'])
G('Course catalogue', ['Course', 'Course outline'], pad=38)
G('Data types', enums)

# ---------- Associations
AS('Specialization', 'Curriculum', '*', '1', kind='comp', sp=(1, 0.5), dp=(0, 0.15))
AS('Knowledge block', 'Curriculum', '*', '1', kind='comp', sp=(0, 0.5), dp=(1, 0.15))
AS('Curriculum course', 'Curriculum', '1..*', '1', kind='comp', sp=(0.5, 0), dp=(0.5, 1))
AS('Elective group', 'Curriculum', '*', '1', kind='comp', sp=(1, 0.1), dp=(0, 0.85))
AS('Elective group', 'Specialization', '*', '0..1', name='narrows for', sp=(0.3, 0), dp=(0.3, 1))
_g = classes['Elective group']; _gx = _g['x'] + _g['w']; _gy = _g['y'] + _g['h']
AS('Elective group', 'Elective group', '*', '0..1', role='parent', sp=(1, 0.8), dp=(0.8, 1),
   wps=[(_gx + 50, _g['y'] + _g['h'] * 0.8), (_gx + 50, _gy + 45), (_g['x'] + _g['w'] * 0.8, _gy + 45)])
AS('Elective group', 'Curriculum course', '*', '*', name='contains', sp=(1, 0.45), dp=(0, 0.5))
AS('Knowledge block', 'Curriculum course', '*', '*', name='classifies', sp=(0.15, 1), dp=(0.9, 0))
AS('Course relation', 'Curriculum course', '*', '1', role='course', sp=(0, 0.3), dp=(1, 0.3))
AS('Course relation', 'Curriculum course', '*', '1', role='related course', sp=(0, 0.8), dp=(1, 0.8))
AS('Curriculum course', 'Course', '*', '1', sp=(0.5, 1), dp=(0.51, 0))
AS('Course outline', 'Course', '*', '1', name='of', sp=(0, 0.3), dp=(1, 0.3))
AS('Course outline', 'Course', '*', '*', name='states relation {kind}', sp=(0, 0.75), dp=(1, 0.75))

TITLE = ''
W, H = 1300, 1365
if __name__ == '__main__':
    out = sys.argv[1]
    svg(os.path.join(out, 'class-diagram-reference-data.svg'), W, H, TITLE)
