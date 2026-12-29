import { PUBLIC_API_URL } from '$env/static/public';
import { auth, getToken } from './auth.js';

const BASE = PUBLIC_API_URL;

export const API_BASE = BASE;

/**
 * Envoie une requete et renvoie le JSON recu, ou leve une erreur au message affichable.
 * @param {string} path
 * @param {RequestInit} [options]
 */
async function request(path, options) {
	const res = await send(path, options);
	return res.status === 204 ? null : res.json();
}

/**
 * @param {string} path
 * @param {RequestInit} [options]
 */
async function send(path, options) {
	/** @type {Response} */
	let res;
	try {
		res = await fetch(`${BASE}${path}`, options);
	} catch {
		// Backend arrete, ou erreur non geree : le navigateur dit seulement « Failed to fetch ».
		throw new Error(
			"Le serveur ne répond pas. Vérifie que le backend tourne et regarde s'il affiche une erreur, puis réessaie."
		);
	}
	if (!res.ok) {
		// @ts-ignore
		if (res.status === 401 && options?.headers?.Authorization) auth.expire();
		let detail = `Une erreur s'est produite (code ${res.status}).`;
		try {
			const body = await res.json();
			if (typeof body.detail === 'string') detail = body.detail;
		} catch {
			// pas de corps JSON, on garde le message general
		}
		const err = new Error(detail);
		// @ts-ignore
		err.status = res.status;
		throw err;
	}
	return res;
}

/** @param {Record<string, string>} [extra] */
function authHeaders(extra = {}) {
	const token = getToken();
	return token ? { ...extra, Authorization: `Bearer ${token}` } : extra;
}

// --- Auth ---

export async function registerUser(email, password, name = '') {
	return request('/api/auth/register', {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ email, password, name })
	});
}

export async function loginUser(email, password) {
	return request('/api/auth/login', {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ email, password })
	});
}

export async function forgotPassword(email) {
	return request('/api/auth/forgot-password', {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ email })
	});
}

export async function resetPassword(token, password) {
	return request('/api/auth/reset-password', {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ token, password })
	});
}

export async function changePassword(currentPassword, newPassword) {
	return request('/api/auth/change-password', {
		method: 'POST',
		headers: authHeaders({ 'Content-Type': 'application/json' }),
		body: JSON.stringify({ current_password: currentPassword, new_password: newPassword })
	});
}

export async function deleteAccount(password) {
	return request('/api/auth/delete-account', {
		method: 'POST',
		headers: authHeaders({ 'Content-Type': 'application/json' }),
		body: JSON.stringify({ password })
	});
}

/** @returns {Promise<{status: string, llm_provider: string}>} */
export async function getHealth() {
	return request('/api/health');
}

// --- Reste de l'API (protege par un token une fois connecte) ---

/** @returns {Promise<import('./personas.js').Persona[]>} */
export async function listPersonas() {
	return request('/api/personas');
}

export async function uploadCv(file) {
	const form = new FormData();
	form.append('file', file);
	return request('/api/cv', { method: 'POST', headers: authHeaders(), body: form });
}

/** @typedef {{id: string, filename: string, created_at: string}} SavedCv */

/** CV du compte, le plus recent d'abord. @returns {Promise<SavedCv[]>} */
export async function listCvs() {
	return request('/api/cv', { headers: authHeaders() });
}

/** @param {string} id */
export async function deleteCv(id) {
	return request(`/api/cv/${id}`, { method: 'DELETE', headers: authHeaders() });
}

/** Texte d'une offre en PDF, a relire avant l'envoi. @param {File} file @returns {Promise<{text: string}>} */
export async function readOfferPdf(file) {
	const form = new FormData();
	form.append('file', file);
	return request('/api/offers/read-pdf', { method: 'POST', headers: authHeaders(), body: form });
}

/** Texte d'une offre en ligne, a relire avant l'envoi. @param {string} url @returns {Promise<{text: string}>} */
export async function readOfferLink(url) {
	return request('/api/offers/read-link', {
		method: 'POST',
		headers: authHeaders({ 'Content-Type': 'application/json' }),
		body: JSON.stringify({ url })
	});
}

export async function createOffer(rawText) {
	return request('/api/offers', {
		method: 'POST',
		headers: authHeaders({ 'Content-Type': 'application/json' }),
		body: JSON.stringify({ raw_text: rawText })
	});
}

/** Compare un CV et une offre deja envoyes (redige par l'IA au premier appel, puis enregistre). */
export async function matchCvOffer(cvId, jobOfferId) {
	return request('/api/match', {
		method: 'POST',
		headers: authHeaders({ 'Content-Type': 'application/json' }),
		body: JSON.stringify({ cv_id: cvId, job_offer_id: jobOfferId })
	});
}

/**
 * @param {string} cvId
 * @param {string} jobOfferId
 * @param {string[]} personas un recruteur, ou deux pour un jury (le premier ouvre l'entretien)
 * @param {import('./settings.js').InterviewSettings} settings
 */
export async function createSession(cvId, jobOfferId, [persona, secondPersona], settings) {
	return request('/api/sessions', {
		method: 'POST',
		headers: authHeaders({ 'Content-Type': 'application/json' }),
		body: JSON.stringify({ cv_id: cvId, job_offer_id: jobOfferId, persona, second_persona: secondPersona ?? null, settings })
	});
}

export async function getSession(id) {
	return request(`/api/sessions/${id}`, { headers: authHeaders() });
}

export async function sendAnswer(id, content) {
	return request(`/api/sessions/${id}/messages`, {
		method: 'POST',
		headers: authHeaders({ 'Content-Type': 'application/json' }),
		body: JSON.stringify({ content })
	});
}

export async function endSession(id) {
	return request(`/api/sessions/${id}/end`, { method: 'POST', headers: authHeaders() });
}

export async function getSummary(id) {
	return request(`/api/sessions/${id}/summary`, { headers: authHeaders() });
}

/** Reponses donnees et versions ameliorees (redigees par l'IA au premier appel, puis enregistrees). */
export async function getAnswerReview(id) {
	return request(`/api/sessions/${id}/answer-review`, { method: 'POST', headers: authHeaders() });
}

export async function getSummaryPdf(id) {
	return (await send(`/api/sessions/${id}/summary.pdf`, { headers: authHeaders() })).blob();
}

/** Statistiques du compte, entretiens en cours et conseils. */
export async function getDashboard() {
	return request('/api/dashboard', { headers: authHeaders() });
}

export async function listHistory() {
	return request('/api/history', { headers: authHeaders() });
}

export async function retrySession(id) {
	return request(`/api/sessions/${id}/retry`, { method: 'POST', headers: authHeaders() });
}

// --- Demo sans compte ---

export async function getDemo() {
	return request('/api/demo');
}

/** Envoie la reponse a la premiere question, ce qui cree la demo. */
export async function startDemo(content) {
	return request('/api/demo', {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ content })
	});
}

/** @param {string} id @param {string} content @param {number} answered nombre de reponses deja envoyees */
export async function answerDemo(id, content, answered) {
	return request(`/api/demo/${id}/answers`, {
		method: 'POST',
		headers: { 'Content-Type': 'application/json' },
		body: JSON.stringify({ content, answered })
	});
}
