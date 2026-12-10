"""Domain model, class diagram 2: student data (UC01-UC08). Grey classes with a dashed border belong to
class diagram 1; only their names are drawn, to attach associations.

Usage: python uml_student_data.py <output dir>  -> class-diagram-student-data.svg
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from uml import *

ENUM = '#f0fdf4'

# ---------- Account and profile
C('Account', 60, 110, ['+ email: string', '+ password (hashed): string', '+ role: Role'])
C('Academic profile', 520, 110, ['+ current semester: Semester [0..1]'])
N('n6', 60, 230, ['{student accounts only}'], to='Account')

# ---------- Academic progress
C('Course result', 60, 400, ['+ status: CourseStatus', '+ score: decimal [0..1]', '+ letter grade: string [0..1]'], w=300)
N('n3', 60, 540, ['{unique (profile, course)}'], w=200, to='Course result')

# ---------- Roadmap planning
C('Scenario', 520, 400, ['+ max credits/semester: int [0..1]', '+ target credits/semester: int [0..1]',
                          '+ graduation deadline: Semester [0..1]', '+ summer semesters: Semester [*]',
                          '+ skipped semesters: Semester [*]', '+ preference priority: string [*]'])
C('Assumption', 440, 640, ['+ kind: AssumptionKind', '+ semester: Semester [0..1]'], w=300)
C('Pinned course', 800, 640, ['+ semester: Semester'])
N('n5', 840, 500, ['{xor}: current scenario', 'or scenario of one plan'], to='Scenario')

# ---------- Plans
C('Plan', 1180, 400, ['+ name: string', '+ is baseline: boolean'])
C('Planned course', 1180, 640, ['+ semester: Semester'])
N('n4', 1430, 420, ['{at most one baseline', ' per profile}'], to='Plan')

# ---------- Classes from diagram 1
C('Curriculum', 1080, 110, [], ref=True)
C('Specialization', 1080, 200, [], ref=True)
C('Course', 60, 980, [], ref=True, w=1540)

# ---------- Data types
EY, ex, enums = 1120, 60, []
for name, stereo, vals in [('Semester', 'datatype', ['academic year: int', 'term: 1 | 2 | summer']),
                           ('Role', 'enumeration', ['student', 'admin']),
                           ('CourseStatus', 'enumeration', ['in progress', 'passed', 'failed']),
                           ('AssumptionKind', 'enumeration', ['will pass', 'will fail', 'offered', 'not offered'])]:
    C(name, ex, EY, vals, stereo=stereo, fill=ENUM, w=240)
    enums.append(name)
    ex += 240 + 30

# ---------- Groups
G('Account and profile', ['Account', 'Academic profile', 'n6'])
G('Academic progress', ['Course result', 'n3'])
G('Roadmap planning', ['Scenario', 'Assumption', 'Pinned course', 'n5'])
G('Plan', ['Plan', 'Planned course', 'n4'])
G('Data types', enums)

# ---------- Associations
MH = classes['Course']
def on_mh(x):
    """Anchor point on the top edge of Course, directly below x."""
    return ((x - MH['x']) / MH['w'], 0)

def bottom_x(name, f):
    c = classes[name]
    return c['x'] + c['w'] * f

AS('Academic profile', 'Account', '0..1', '1', sp=(0, 0.5), dp=(1, 0.3))
AS('Academic profile', 'Curriculum', '*', '1', name='follows', sp=(1, 0.5), dp=(0, 0.5))
AS('Academic profile', 'Specialization', '*', '0..1', name='aims at', sp=(1, 0.9), dp=(0, 0.5))
AS('Course result', 'Academic profile', '*', '1', kind='comp', sp=(0.6, 0), dp=(0.15, 1))
AS('Scenario', 'Academic profile', '0..1', '1', kind='comp', name='current', sp=(0.45, 0), dp=(0.5, 1))
AS('Plan', 'Academic profile', '*', '1', kind='comp', sp=(0.9, 0), dp=(0.9, 1))
AS('Scenario', 'Plan', '1', '1', kind='comp', name='created by', sp=(1, 0.3), dp=(0, 0.5))
AS('Planned course', 'Plan', '1..*', '1', kind='comp', sp=(0.5, 0), dp=(0.5, 1))
AS('Assumption', 'Scenario', '*', '1', kind='comp', sp=(0.41, 0), dp=(0.15, 1))
AS('Pinned course', 'Scenario', '*', '1', kind='comp', sp=(0.2, 0), dp=(0.97, 1))
AS('Course result', 'Course', '*', '1', sp=(0.97, 1), dp=on_mh(bottom_x('Course result', 0.97)))
AS('Scenario', 'Course', '*', '*', name='wants to take', sp=(0.85, 1), dp=on_mh(bottom_x('Scenario', 0.85)))
AS('Assumption', 'Course', '*', '1', sp=(0.5, 1), dp=on_mh(bottom_x('Assumption', 0.5)))
AS('Pinned course', 'Course', '*', '1', sp=(0.5, 1), dp=on_mh(bottom_x('Pinned course', 0.5)))
AS('Planned course', 'Course', '*', '1', sp=(0.5, 1), dp=on_mh(bottom_x('Planned course', 0.5)))

TITLE = ''
W, H = 1680, 1330
if __name__ == '__main__':
    out = sys.argv[1]
    svg(os.path.join(out, 'class-diagram-student-data.svg'), W, H, TITLE)
