/** @typedef {import('./api.js').SavedCv} SavedCv */

/** La liste avec ce CV en tete, sans doublon. @param {SavedCv[]} cvs @param {SavedCv} cv */
export function withCv(cvs, cv) {
	return [cv, ...cvs.filter((other) => other.id !== cv.id)];
}

/** @param {string} date */
export function shortDate(date) {
	return new Date(date).toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' });
}
