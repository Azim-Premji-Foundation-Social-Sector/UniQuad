// Grade colour bands from Student Portal Settings > Grading Colours.
// Each band's label lists its grades ("A+ / A / S"), so the label also decides which grades
// take that band's colour. A failing grade (per the course's grading schema, from the server)
// is always "fail"; a grade in no list takes the general Grade Color.

function gradeSet(label) {
	return new Set(
		String(label || "")
			.split(/[\/,|]/)
			.map((g) => g.trim().toUpperCase())
			.filter(Boolean),
	);
}

export function makeGradeBands(settings = {}) {
	const bands = [
		["excellent", gradeSet(settings.grade_excellent_label)],
		["good", gradeSet(settings.grade_good_label)],
		["average", gradeSet(settings.grade_average_label)],
		["fail", gradeSet(settings.grade_fail_label)],
	];
	return function band(grade, isFail = false) {
		if (!grade) return "pending";
		if (isFail) return "fail";
		const g = String(grade).trim().toUpperCase();
		for (const [name, set] of bands) if (set.has(g)) return name;
		return "default";
	};
}

/** The legend under the grades: [{ band, label }] for the bands that have a label. */
export function gradeLegend(settings = {}) {
	return [
		["excellent", settings.grade_excellent_label],
		["good", settings.grade_good_label],
		["average", settings.grade_average_label],
		["fail", settings.grade_fail_label],
	]
		.filter(([, label]) => label)
		.map(([band, label]) => ({ band, label }));
}

// Full class names (index.css), so Tailwind keeps them: never build these from strings.
export const GRADE_CLASS = {
	excellent: "sp-grade-excellent",
	good: "sp-grade-good",
	average: "sp-grade-average",
	fail: "sp-grade-fail",
	default: "sp-grade-default",
	pending: "sp-grade-pending",
};
