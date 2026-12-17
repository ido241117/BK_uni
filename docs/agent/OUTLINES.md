# Outlines for reports

For **Degree Planning Model**, **Evaluation and Results**, inspect branch **research-pipeline** for the source of truth.
## Degree Planning Model and Methods
*Introduce the section layout, finish after finalizing all section outlines*

>Note: The section titles need review. The wording and phrasing needs grammartical review and truth-validity too. The core content of a section will be denoted **Core**

General flow:
- What is the big picture? What is the landscape here? Answer: Input, output, the curriculum has many caveats, etc.
- How would we approach it? Answer: By set representation, csp modeling.
- How would we implement it? Answer: By comparing two solvers, and we acknowledge the differences between two ways of encoding/programming.
- Anything else? Answer: Repair and explaination needs some remarks, and right now, we temporarily implemented 2 ways....

### A look at our Planning Problem
**What to provide**: A landscape and specificity on our target curriculum instance.

**What readers know after this section**: Input and output of our system, the landscape of the curriculum we work on. We intend to provide the readers what the big picture is and what to note, and therefore, no concrete example yet.

This work focuses on 2023 CS curriculum of HCMUT, with the aim to extending our formulations and solving methods to other curriculums and universities as well.

We would introduce the landscape of the in-question curriculum instance first, and then dive into how we formulate the problem and how we deal with the problem (solving methods).

**-CORE-** First, we define the input and output---the readers must have in mind what our systems expect to receive and produce. 

Second, we analyze the curriculum. We would begin with a simple analysis first - What upper bound (if exists) and lower bound (if exists) is imposed for our problem with these simple numbers first. Next, we dive into the circular analysis to utilize established methods for a formal analysis on CPN. 

Finally, we would make a few remarks on the problem. Our regulations have many situations we have to deal with:
- Where the surplus would go?
- What if the courses bound a constraint on another courses in the same semester fail? With the other course fails too or get suspended results? -> We don't deal with this and expect the user to change the plan (via student/exogenous input) and scenario when this happends
- Assumed failure: can only apply on the courses
- Elective courses: need symmetry breaking because courses in the same elective group would provide similar benefits. A specialization only limits the choice, not affect anything else. On the solver side, we would choose randomly (check this via solvers in research-pipeline), while on the web UI - we only show the elective course group slot for uniform-credit elective group, and students can choose their course in the slot. Free elective courses does not have uniform credits, a free elective course typically has either 3 or 4 credits, therefore... [compare between the web UI and how the solver deals with this]
- Summer term: an optional choice for student, only plan when student opts in
- Special course: Internship - the solver treat them as any other courses, but in reality, this is one of the courses that may need further guidance from the faculty.

These are all the notes we need to keep in mind if we want to proceed the problem around HCMUT instance.

### Formulation 

**What to provide**: Study regulation representation and appy it on our main focus - HCMUT instance. 

**What readers know after this section**: How HCMUT regulations are represented and how its representation can be adapted. How the regulation of HCMUT works? (which is the example). Why would we represent study regulations? To provide a way to model constraints - because our constraints are centered around the regulations


**-CORE-** First, introduce the general formulation in details. What a regulation is, what an input is, what planning strategy is, why do we separate them,.... Then introduce how all of them are applied on HCMUT instance.

**-CORE-** Next, we provide an example to show how the constraints/regulations work on the sets/entities.

### CSP as a Planning Problem

**What to provide**: The previous section introduces the constraints, and this section introduces a complete search problem.

**What readers know after this section**: Our full model of the planning problem, which can be applied onto any kinds of solvers. The readers will know what decision variables, what domains, what kinds of constraints the problems are centered around, and what kinds of objectives we're using.

First, the motivation to choose CSP (already have the table---which is sufficient).

**-CORE-** Then we show the planner architecture

**-CORE-** Second, introduce the decision variables and their domain.

Third, introduce the constraints. The constraints are what defined in the previous section, and we'll show some extra information about these constraints too. One information is that: all constraints are linear with respect to our decision variables, so this is an ILP or pseudo-boolean problem. **-CORE-** This means we can use ILP, CP, SAT or any kinds of logic programming solvers (this conclusion is important).  

Finally, some extra remarks about Graduation Semester, Objectives, and Solution Semantics. We should explicitly say that these are something like caveats that the readers should keep in mind.


### Solver Encoding

**What to provide**: The previous section introduces the constraints, and this section introduces a complete search problem.

**What readers know after this section**: Our full model of the planning problem, which can be applied onto any kinds of solvers. The readers will know what decision variables, what domains, what kinds of constraints the problems are centered around, and what kinds of objectives we're using.

First, say we would use 2 solver: clingo and CP-SAT, introduce what kinds of programming each on targets (ASP vs CP). What kinds of formulation each solver leans toward (ASP - SAT, CP - ILP).

**-CORE-** ASP solver: we implement two kinds - the first is based on the set encoding of Hahn's paper, which aims to provide a way to easily encode the set representation. The second way is a mroe straightforward implementation - aim for a clean and optimized ASP. This section must have a table compare 3 preresenting encoding rules of 2 kinds of ASP.

One caveat: this does not mean the ASP set is not optimized, but it needs the set knowledge of the representation in order to correctly program, therefore it is indeed semantically difficult for ASP programmers.  

**-CORE-** A table to compare the three ways of encoding of some representative constraints: ASP set, ASP, CP-SAT. We have some remarks on the table as well.

### Rule-Grounded Explanation and Repair
**What to provide**: How we address the explanation and repair problem - related to the explanation objective.

**What readers know after this section**: Our minimal set repair and heuristic method, which case implement this, and which case our software prioritize (the software prefer the heuristic way). 

Right now, we have two ways to address this: the formal method vs heuristic method (don't mention ASP and CP-SAT do it separately, this section focuses on the methods only). 

First, stay which method does which in details.

Second, compare two methods, including what it best at and when we should use each method?

### Discussion & Extension
Move onto a seperate section later on (after the Evaluation part) instead of just a subsection

The discussion must refer back to the objectives in the Introduction (common goals CG, research goals RG, system goals SG) and state how far each one is met.




## Evaluation & Results
Introduce which questions we would address in this phase (the 3 questions + the software system evaluation)

A table to for comparing each question, what it answers, what kinds of data each part of it uses, etc.

### Q1 Correctness: is the answer right?
  **-CORE-** Constraints: constraint cases + mutation check (all solvers)
  
  **-CORE-** Goals: goal-agreemen check

  **-CORE-** Check, repair and explain (small cases, brute force) ASP planner: all three modes, CP-SAT (heuristic): repair and explain

### Q2  Solver comparison: how does it perform at full size (taken from synthetic student records)?
    Mention the synthetic student construction (the main synthetic pipeline including agent-based model, grade model, evaluation of synthetic records, etc. goes into appendix) and take one example of a synthetic records. 

  ASP ablation study -> into appendix
  
  **-CORE-** Plan generation - families A, B, D: ASP, CP-SAT (branch)
  
  **-CORE-** Infeasible inputs and drafts   families C, F: causes named, time
  
  LLM comparison, including its test set and preflight

### Q3 Cohort evaluation


### Software System Evaluation


### A real student case
Pick a case that can showcase the differences between:
- Priority of objectives
- How lexicography objective affects
- **CORE** Solver's adaptability to what-if scenario (important to illustrate how rule-grounded explanability is addressed in our system)
- How greedy vs real solver address the plan and what-if scenario

## Conclusion & Next phase

### Conclusion
No bullet points, make paragraphs only.

For software side of the project, read section **System Design**, **System Analysis**, **System Implementation**. Something like: we have completed the system design and system architecture, with the implementation of backend, frontend, database, solver service, etc.


### Next-phase Plan
Plan for the next phase of the project:
- On the software system side: *Waiting for Thien*

- On the research side:
    - Formulation & Modeling: Apply formulation on a second program of HCMUT and a second university regulation. Apply CSP solver on a second program of HCMUT. Add a prediction/classification model for GPA prediction, interest tagging or any other ways to choose a specific elective course to a student's tatse.
    - Solvers/planners: Add, implement and compare more solvers/planners (e.g. local search, metaheuristics, etc). Trace what each solver searches for their plans and analyse the traces. More optimization on search strategies.
    - Evaluation: Use real student records. Callibrate synthetic student records. Estashblish a concrete baseline.

- For better integrate between both sides: e.g. improve the solver services and solving UI, etc....
    - User study: how useful the explanation is (related to both sides: the research side computes the explanation, the software side presents it)

