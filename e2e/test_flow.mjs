// Test de bout en bout (optionnel) : simule le parcours complet dans un vrai
// navigateur avec Playwright, de l'inscription a la fiche recapitulative, puis
// l'historique, la reconnexion et la suppression du compte. Sert a verifier que le backend (port 8000) et
// le frontend (port 5173) fonctionnent bien ensemble.
//
// Pour l'utiliser, depuis le dossier callback-project :
//   npm install --no-save playwright
//   npx playwright install chromium
//   (backend lance sur :8000 avec LLM_PROVIDER=mock, frontend lance sur :5173)
//   node e2e/test_flow.mjs
//
// Chaque execution cree un compte e2e-...@example.com dans la base utilisee par le
// backend, et le supprime a la fin si tout s'est bien passe. Pour ne pas les melanger a tes donnees,
// lance le backend sur une base a part avant le test :
//   Mac/Linux  : DATABASE_URL=sqlite:///./e2e.db uvicorn app.main:app --port 8000
//   PowerShell : $env:DATABASE_URL="sqlite:///./e2e.db"; uvicorn app.main:app --port 8000
//
// Adresses modifiables avec E2E_WEB_URL et E2E_API_URL. Garde "localhost" et non
// "127.0.0.1" pour le site : le backend n'autorise que FRONTEND_ORIGIN (CORS).

import { chromium } from 'playwright';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const WEB_URL = process.env.E2E_WEB_URL ?? 'http://localhost:5173';
const API_URL = process.env.E2E_API_URL ?? 'http://localhost:8000';

const ROOT = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const CV_PATH = path.join(ROOT, 'sample_data', 'cv_exemple.pdf');

const EMAIL = `e2e-${Date.now()}@example.com`;
const PASSWORD = 'motdepasse-e2e';

const OFFER_TEXT = `Developpeur Fullstack en alternance
Niji Nantes

Nous recherchons un(e) alternant(e) developpeur/developpeuse fullstack. Stack : React, FastAPI, PostgreSQL. Profil junior bienvenu.`;

const INTRO_ANSWER =
	"Je suis etudiante en cycle ingenieur informatique a l'UTBM, apres un diplome de developpement logiciel.";
const VAGUE_ANSWER = "Oui j'ai deja fait ca.";
const DETAILED_ANSWER =
	"Sur mon projet LifeCard, j'ai migre l'adapter Vercel et resolu une incompatibilite SQLite en environnement serverless, ce qui a stabilise le deploiement pour plusieurs releases suivantes.";

// Nombre maximal de reponses avant de considerer que l'entretien ne se termine pas.
const MAX_ANSWERS = 15;

/** Verifie que le backend repond et renvoie le fournisseur LLM utilise. */
async function checkBackend() {
	try {
		const res = await fetch(`${API_URL}/api/health`);
		return (await res.json()).llm_provider;
	} catch (err) {
		throw new Error(`Backend injoignable sur ${API_URL} : lance-le avant le test (${err.message}).`);
	}
}

/** Ouvre une page et attend que SvelteKit ait fini de la rendre interactive. */
async function open(page, pathname) {
	await page.goto(WEB_URL + pathname);
	await page.waitForLoadState('networkidle');
}

/** Envoie une reponse, attend celle du backend et renvoie l'entretien a jour. */
async function answer(page, content) {
	await page.fill('textarea', content);
	const [res] = await Promise.all([
		page.waitForResponse((r) => r.request().method() === 'POST' && r.url().endsWith('/messages')),
		page.click('button:has-text("Envoyer")')
	]);
	if (!res.ok()) throw new Error(`Reponse refusee par le backend (${res.status()}) : ${await res.text()}`);
	const session = await res.json();
	// Le message du recruteur doit aussi apparaitre a l'ecran.
	await page.getByText(session.messages.at(-1).content, { exact: true }).last().waitFor();
	return session;
}

async function run(page, provider) {
	console.log(`1) Page d'accueil puis inscription avec ${EMAIL}...`);
	await open(page, '/');
	await page.waitForURL(/\/welcome/);
	await page.waitForLoadState('networkidle');
	await page.locator('a[href="/signup"]').first().click();
	await page.waitForURL(/\/signup/);
	await page.fill('input[autocomplete="name"]', 'Test');
	await page.fill('input[type="email"]', EMAIL);
	await page.locator('input[type="password"]').nth(0).fill(PASSWORD);
	await page.locator('input[type="password"]').nth(1).fill(PASSWORD);
	await page.click('button[type="submit"]');
	await page.waitForSelector('text=Prépare ton prochain entretien');
	console.log('   -> compte cree et connecte');

	await page.click('a:has-text("Tableau de bord")');
	await page.waitForSelector('text=Passe ton premier entretien');
	await page.click('a:has-text("Commencer mon premier entretien")');
	await page.waitForSelector('text=Prépare ton prochain entretien');
	console.log('   -> tableau de bord vide affiche');

	console.log('2) Upload du CV...');
	await page.setInputFiles('#cv-file', CV_PATH);
	await page.waitForSelector('text=cv_exemple.pdf');

	console.log("3) Offre : PDF, lien refuse, puis texte colle...");
	await page.setInputFiles('#offer-file', CV_PATH);
	await page.waitForSelector('text=Texte lu depuis cv_exemple.pdf');
	if (!(await page.inputValue('textarea'))) throw new Error("Le texte du PDF n'est pas dans le formulaire.");
	await page.getByLabel("Lien de l'offre").fill('http://localhost/offre');
	await page.click('button:has-text("Lire le lien")');
	await page.waitForSelector("text=Ce lien n'est pas valide");
	await page.fill('textarea', OFFER_TEXT);

	console.log('3 bis) Analyse CV / offre...');
	await page.click('button:has-text("Analyser mon CV")');
	await page.waitForSelector('text=Questions probables');

	console.log("4) Selection d'une persona et des reglages...");
	await page.getByRole('button', { name: /^Marc/ }).click();
	await page.getByText('Difficile', { exact: true }).click();
	await page.waitForSelector("text=jusqu'à deux relances");

	console.log("5) Clic sur Commencer à l'écrit...");
	await page.click('button:has-text("Commencer à l\'écrit")');
	await page.waitForURL(/\/interview\//);
	await page.waitForSelector('text=Je suis Marc');
	console.log('   -> redirige vers', page.url());

	console.log("6) Reponse a la question d'ouverture...");
	await answer(page, INTRO_ANSWER);

	console.log('6 bis) Question posee au recruteur : il repond et garde la meme question...');
	const asked = await answer(page, 'Quel est le salaire ?');
	await page.getByText('répond à ta question').waitFor();
	if (asked.step !== 2) throw new Error("Une question du candidat ne doit pas changer d'etape.");

	console.log('7) Reponse volontairement vague (doit declencher une relance)...');
	let session = await answer(page, VAGUE_ANSWER);
	if (session.messages.at(-1).is_followup) {
		console.log('   -> relance affichee');
	} else if (provider === 'mock') {
		throw new Error('Relance attendue apres une reponse vague, mais le recruteur est passe a la suite.');
	} else {
		console.log(`   -> pas de relance (possible avec ${provider}, qui juge lui-meme la reponse)`);
	}

	console.log("8) Reponses detaillees jusqu'a la fin du questionnaire...");
	let count = 0;
	while (session.status === 'active') {
		if (++count > MAX_ANSWERS) throw new Error(`Entretien toujours en cours apres ${MAX_ANSWERS} reponses.`);
		session = await answer(page, session.your_turn ? "Non, c'est très clair, merci." : DETAILED_ANSWER);
	}
	await page.waitForSelector('text=entretien est terminé');
	console.log(`   -> entretien termine apres ${count} reponses detaillees`);

	console.log("9) Clic sur Voir le bilan...");
	await page.click('button:has-text("Voir le bilan")');
	await page.waitForURL(/\/summary\//);
	for (const text of ['Ce qui a plu', 'La réponse à retravailler', 'Points forts', 'À travailler', 'Évaluation par critère']) {
		await page.waitForSelector(`text=${text}`);
	}
	console.log('   -> fiche recapitulative affichee');

	console.log("10) Bascule vers l'onglet Transcript complet...");
	await page.click('button:has-text("Transcript complet")');
	await page.getByText(VAGUE_ANSWER, { exact: true }).waitFor();

	console.log('10 bis) Reponses ameliorees, puis PDF...');
	await page.click('button:has-text("Réponses améliorées")');
	await page.getByText('Version plus convaincante').first().waitFor();
	const [download] = await Promise.all([
		page.waitForEvent('download'),
		page.getByRole('button', { name: 'PDF', exact: true }).click()
	]);
	const pdf = await readFile(await download.path());
	if (pdf.subarray(0, 5).toString() !== '%PDF-') throw new Error("Le fichier telecharge n'est pas un PDF.");
	console.log('   -> PDF telecharge :', download.suggestedFilename());

	console.log("11) Retour à l'historique...");
	await page.click("text=Retour à l'historique");
	await page.waitForURL(/\/history/);
	await page.waitForSelector('text=Niji Nantes');

	console.log('12) Clic sur Retenter...');
	await page.click('button:has-text("Retenter")');
	await page.waitForURL(/\/interview\//);
	await page.waitForSelector('text=Je suis Marc');
	await page.waitForSelector('text=Difficile'); // les reglages sont gardes
	console.log('   -> nouvel entretien lance :', page.url());

	console.log('12 bis) Le CV est propose pour une nouvelle offre...');
	await page.click('a:has-text("Nouvel entretien")');
	const savedCv = page.getByRole('radio', { name: /cv_exemple\.pdf/ });
	await savedCv.waitFor();
	if ((await savedCv.count()) !== 1 || !(await savedCv.isChecked())) throw new Error('Le CV enregistre doit etre choisi.');

	console.log('13) Deconnexion puis reconnexion...');
	await page.click('button:has-text("Se déconnecter")');
	await page.waitForFunction(() => !localStorage.getItem('callback_auth'));
	await open(page, '/login');
	await page.fill('input[type="email"]', EMAIL);
	await page.fill('input[type="password"]', PASSWORD);
	await page.click('button[type="submit"]');
	await page.waitForURL(/\/dashboard$/);
	await page.waitForSelector('text=Reprendre un entretien en cours');
	for (const text of ['Dernière note', 'Tes notes par critère', 'À travailler maintenant', 'Ton activité', 'Par poste']) {
		await page.waitForSelector(`text=${text}`);
	}
	console.log('   -> tableau de bord affiche apres la connexion');
	await page.click('a[href="/history"]');
	await page.waitForSelector('text=2 entretiens simules');
	console.log('   -> les deux entretiens sont toujours dans le compte');

	console.log('14) Suppression du CV, puis du compte...');
	await page.click('a[aria-label="Mon compte"]');
	await page.waitForURL(/\/account$/);
	await page.click('button[aria-label="Supprimer cv_exemple.pdf"]');
	await page.click('button:has-text("Supprimer ce CV")');
	await page.waitForSelector("text=Aucun CV pour l'instant");
	await page.click('button:has-text("Supprimer mon compte")');
	const confirmation = page.getByLabel('Ton mot de passe, pour confirmer');
	await confirmation.fill('mauvais-mot-de-passe');
	await page.click('button:has-text("Supprimer définitivement")');
	await page.waitForSelector("text=Rien n'a été supprimé");
	await confirmation.fill(PASSWORD);
	await page.click('button:has-text("Supprimer définitivement")');
	await page.waitForURL(/\/account\/deleted/);
	await page.waitForFunction(() => !localStorage.getItem('callback_auth'));
	await open(page, '/login');
	await page.fill('input[type="email"]', EMAIL);
	await page.fill('input[type="password"]', PASSWORD);
	await page.click('button[type="submit"]');
	await page.waitForSelector('text=Email ou mot de passe incorrect');
	console.log('   -> compte supprime, connexion refusee');
}

async function main() {
	const provider = await checkBackend();
	const browser = await chromium.launch();
	try {
		const page = await browser.newPage();
		// Un vrai modele met plus longtemps a repondre que le mock.
		page.setDefaultTimeout(provider === 'mock' ? 15000 : 60000);
		page.on('pageerror', (err) => console.log('PAGE ERROR:', err.message));
		try {
			await run(page, provider);
		} catch (err) {
			// Le message d'erreur affiche par le site explique souvent l'echec.
			const shown = await page.locator('.text-red-800').allInnerTexts().catch(() => []);
			console.error(`Echec sur ${page.url()}`, shown.length ? `— le site affiche : ${shown.join(' / ')}` : '');
			throw err;
		}
	} finally {
		await browser.close();
	}
	console.log('\nE2E TEST OK — parcours complet valide dans un vrai navigateur.');
}

main().catch((err) => {
	console.error('E2E TEST FAILED:', err);
	process.exit(1);
});
