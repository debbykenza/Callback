// Informations affichees sur les pages Confidentialite et A propos, a remplir avant la mise en ligne.
// Tant qu'une valeur est vide, la page montre un repere « A completer » bien visible.
export const site = {
	// Nom de la personne (ou de l'entreprise) responsable du site.
	owner: '',
	// Adresse a laquelle les visiteurs peuvent ecrire au sujet de leurs donnees.
	contactEmail: '',
	// Hebergeur du site et de la base, avec le pays. Ex : 'Exemple SAS (France)'.
	host: '',
	// Offre de la cle Gemini : 'gratuite' ou 'payante'. Google traite les donnees differemment.
	geminiPlan: '',

	// Page A propos. Nom affiche ; `owner`, plus haut, sert a la page de confidentialite.
	authorName: 'Keni',
	// Depot du code.
	githubUrl: 'https://github.com/debbykenza/Callback',
	// Lien complet du profil. Ex : 'https://www.linkedin.com/in/...' Vide : rien ne s'affiche.
	linkedinUrl: '',
	// Pourquoi L’entrevue a ete cree, en une ou deux phrases. Entre `accents graves` : le texte
	// peut alors contenir des apostrophes.
	projectReason: `La plupart des entraînements à l'entretien posent les mêmes questions à tout le monde. L’entrevue part d'une vraie offre et de ton propre CV, pour que tu t'entraînes sur les questions qu'un recruteur pourrait vraiment te poser.`
};
