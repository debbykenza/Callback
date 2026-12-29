/** Vrai si le texte est un lien et rien d'autre. @param {string} text */
export function isLink(text) {
	return /^(https?:\/\/|www\.)\S+$/i.test(text.trim());
}

/** Nom du site d'un lien, pour l'afficher. @param {string} link */
export function siteName(link) {
	try {
		return new URL(link.includes('://') ? link : `https://${link}`).hostname.replace(/^www\./, '');
	} catch {
		return 'ce lien';
	}
}
