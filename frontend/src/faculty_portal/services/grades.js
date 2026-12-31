// Grades page endpoints (slcm.api.faculty_grades, slcm.api.faculty_assessment_marks).
// Reads are GET, writes POST; downloads open as GET URLs.
import { fileUrl, getMethod, postMethod } from "./api";

const G = "slcm.api.faculty_grades";
const A = "slcm.api.faculty_assessment_marks";

const ctx = (c) => ({ course: c.course, academic_term: c.academic_term, exam_plan: c.exam_plan || undefined });

export const gradesApi = {
	courses: () => getMethod(`${G}.get_courses`),
	sheet: (c) => getMethod(`${G}.get_grade_sheet`, ctx(c)),
	reexam: (c) => getMethod(`${G}.get_reexam_sheet`, ctx(c)),
	saveChanges: (c, changes) => postMethod(`${G}.save_changes`, { ...ctx(c), changes: JSON.stringify(changes) }),
	setStatus: (c, status, students) =>
		postMethod(`${G}.set_status`, { ...ctx(c), status, students: JSON.stringify(students) }),
	autoGenerate: (c) => postMethod(`${G}.auto_generate_grades`, ctx(c)),
	templateUrl: (c) => fileUrl(`${G}.download_template`, ctx(c)),
	importMarks: (c, filedata, filename, apply) =>
		postMethod(`${G}.import_marks`, { ...ctx(c), filedata, filename, apply: apply ? 1 : 0 }),
};

const actx = (c, item) => ({ course: c.course, academic_term: c.academic_term, ...(item ? { schedule_item: item } : {}) });

export const assessmentApi = {
	list: (c) => getMethod(`${A}.get_assessments`, actx(c)),
	sheet: (c, item) => getMethod(`${A}.get_marks_sheet`, actx(c, item)),
	save: (c, item, rows) => postMethod(`${A}.save_marks`, { ...actx(c, item), rows: JSON.stringify(rows) }),
	sheetUrl: (c, item) => fileUrl(`${A}.download_sheet`, actx(c, item)),
	importSheet: (c, item, filedata, filename, apply) =>
		postMethod(`${A}.import_sheet`, { ...actx(c, item), filedata, filename, apply: apply ? 1 : 0 }),
};
