// Apparence des recruteurs (noms, styles et fonctions viennent du backend, /api/personas).

/**
 * @typedef {{id: string, name: string, tag: string, title: string, retired: boolean}} Persona
 * @typedef {{color: string, bubble: string, ink: string, bright: string, photo: boolean, convinced: string}} PersonaLook
 */

/**
 * color : barres et bandeaux ; bubble et ink : bulle de message et texte sur fond clair ; bright :
 * cadre pendant la visio, sur fond sombre. Deux recruteurs d'un jury doivent se distinguer.
 * @type {Record<string, PersonaLook>}
 */
const LOOKS = {
	claire: { color: '#0d9488', bubble: '#e3f8f4', ink: '#0f766e', bright: '#2dd4bf', photo: true, convinced: 'Convaincue' },
	marc: { color: '#c2661f', bubble: '#fdeedd', ink: '#8a4415', bright: '#f0923f', photo: true, convinced: 'Convaincu' },
	lea: { color: '#4a5fb0', bubble: '#e8ecfa', ink: '#3a4a92', bright: '#93a5f5', photo: true, convinced: 'Convaincue' },
	jade: { color: '#a8446f', bubble: '#fbe8ef', ink: '#86304f', bright: '#f08db4', photo: true, convinced: 'Convaincue' },
	// N'est plus propose, mais d'anciens entretiens l'utilisent.
	hugo: { color: '#134e4a', bubble: '#e6f1ef', ink: '#134e4a', bright: '#5fb3a8', photo: false, convinced: 'Convaincu' }
};

/** @param {string} id */
export function personaLook(id) {
	return LOOKS[id] ?? LOOKS.hugo;
}

/** @param {string} name */
export function personaInitial(name) {
	return (name || '?').charAt(0).toUpperCase();
}

/** « Claire et Marc ». @param {string[]} ids @param {Persona[]} personas */
export function personaNames(ids, personas) {
	return ids.map((id) => personas.find((p) => p.id === id)?.name ?? id).join(' et ');
}

/** Avis d'un recruteur d'apres sa note. @param {number} score @returns {'yes' | 'maybe' | 'no'} */
export function verdict(score) {
	return score >= 70 ? 'yes' : score >= 50 ? 'maybe' : 'no';
}

/** « Convaincue », « Encore un doute »... @param {string} id @param {number} score */
export function verdictLabel(id, score) {
	const { convinced } = personaLook(id);
	return { yes: convinced, maybe: 'Encore un doute', no: `Pas ${convinced.toLowerCase()}` }[verdict(score)];
}

/**
 * Titre de la fiche : « Claire te retient, Marc hésite ».
 * @param {{persona: string, score: number}[]} opinions @param {Persona[]} personas
 */
export function verdictTitle(opinions, personas) {
	const [first, second] = opinions;
	const name = (/** @type {string} */ id) => personaNames([id], personas);
	if (second && verdict(first.score) === verdict(second.score)) {
		const words = [first, second].map((o) => personaLook(o.persona).convinced.toLowerCase());
		const convinced = words.every((w) => w.endsWith('e')) ? 'convaincues' : 'convaincus';
		const verb = { yes: 'te retiennent', maybe: 'hésitent', no: `ne sont pas ${convinced}` }[verdict(first.score)];
		return `${name(first.persona)} et ${name(second.persona)} ${verb}`;
	}
	return opinions
		.map(({ persona, score }) => {
			const no = `n'est pas ${personaLook(persona).convinced.toLowerCase()}`;
			return `${name(persona)} ${{ yes: 'te retient', maybe: 'hésite', no }[verdict(score)]}`;
		})
		.join(', ');
}
