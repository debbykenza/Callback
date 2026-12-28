// Reglages d'entretien : memes valeurs que backend/app/interview_options.py.

/** @typedef {{duration: string, difficulty: string, focus: string, language: string}} InterviewSettings */

/** @type {InterviewSettings} */
export const DEFAULT_SETTINGS = { duration: 'standard', difficulty: 'standard', focus: 'mixed', language: 'fr' };

/** @type {{key: keyof InterviewSettings, title: string, options: {value: string, label: string, hint: string}[]}[]} */
export const SETTINGS = [
	{
		key: 'focus',
		title: "Type d'entretien",
		options: [
			{ value: 'mixed', label: 'Mixte', hint: "Les compétences de l'offre, puis ta motivation." },
			{ value: 'hr', label: 'RH', hint: "Travail en équipe, organisation, désaccords : des situations que tu as vécues." },
			{ value: 'technical', label: 'Technique', hint: 'Tes méthodes, tes outils et tes choix dans ce métier.' },
			{ value: 'motivation', label: 'Motivation', hint: "Ton projet, ce poste et cette entreprise." }
		]
	},
	{
		key: 'duration',
		title: 'Durée',
		options: [
			{ value: 'short', label: 'Court', hint: 'Environ 10 minutes, 4 questions.' },
			{ value: 'standard', label: 'Normal', hint: '15 à 20 minutes, 5 questions.' },
			{ value: 'long', label: 'Long', hint: '25 à 35 minutes, 8 questions.' }
		]
	},
	{
		key: 'difficulty',
		title: 'Difficulté',
		options: [
			{ value: 'easy', label: 'Facile', hint: 'Questions simples, sans relance.' },
			{ value: 'standard', label: 'Normale', hint: 'Une relance si ta réponse reste vague.' },
			{ value: 'hard', label: 'Difficile', hint: "Questions exigeantes, jusqu'à deux relances." }
		]
	},
	{
		key: 'language',
		title: 'Langue',
		options: [
			{ value: 'fr', label: 'Français', hint: 'Questions et réponses en français.' },
			{ value: 'en', label: 'Anglais', hint: 'Questions et réponses en anglais, fiche en français.' }
		]
	}
];

/** @param {keyof InterviewSettings} key @param {string} value */
export function settingOption(key, value) {
	return SETTINGS.find((s) => s.key === key)?.options.find((o) => o.value === value);
}

/** « Technique · Difficile · En anglais » ; vide avec les reglages par defaut. @param {InterviewSettings | undefined} settings */
export function settingsLabel(settings) {
	if (!settings) return '';
	return SETTINGS.filter((s) => settings[s.key] !== DEFAULT_SETTINGS[s.key])
		.map((s) => (s.key === 'language' ? 'En anglais' : settingOption(s.key, settings[s.key])?.label))
		.filter(Boolean)
		.join(' · ');
}
