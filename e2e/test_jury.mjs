// Test de l'entretien devant un jury, a l'ecrit puis en visio, dans un vrai navigateur avec un
// micro et une camera simules. Le faux Gemini Live de fake_voice_backend.py evite toute cle d'API.
//
// Depuis le dossier callback-project (installation de Playwright : voir test_flow.mjs) :
//   python e2e/fake_voice_backend.py      (dans un terminal)
//   npm run dev                           (dans frontend/, un autre terminal)
//   node e2e/test_jury.mjs
//
// E2E_SHOTS=dossier enregistre une capture de chaque ecran.

import { chromium } from 'playwright';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const WEB_URL = process.env.E2E_WEB_URL ?? 'http://localhost:5173';
const SHOTS = process.env.E2E_SHOTS;
const ROOT = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const OFFER = `Développeur fullstack en alternance
Niji Nantes

Nous recherchons un(e) alternant(e). Stack : React, FastAPI, PostgreSQL.`;
const VAGUE = "Oui j'ai déjà fait ça.";
const CONCRETE =
	"Sur mon projet LifeCard, j'ai migré l'adapter Vercel et résolu une incompatibilité SQLite en environnement serverless, ce qui a stabilisé le déploiement pour 3 versions.";

const shot = async (page, name) => {
	if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `${name}.png`), fullPage: true });
};
const button = (page, name) => page.getByRole('button', { name, exact: true });
const see = (page, text) => page.getByText(text).first().waitFor();

function check(condition, message) {
	if (!condition) throw new Error(message);
}

const pick = (page, name) => page.getByRole('button', { name: new RegExp(`^${name}`) }).click();

async function prepare(page) {
	await page.goto(`${WEB_URL}/`);
	await page.waitForLoadState('networkidle');
	await page.setInputFiles('#cv-file', path.join(ROOT, 'sample_data', 'cv_exemple.pdf'));
	await page.fill('textarea', OFFER);
}

async function signUp(page) {
	await page.goto(`${WEB_URL}/signup`);
	await page.waitForLoadState('networkidle');
	await page.fill('input[autocomplete="name"]', 'Test');
	await page.fill('input[type="email"]', `jury-${Date.now()}@example.com`);
	await page.locator('input[type="password"]').nth(0).fill('motdepasse-e2e');
	await page.locator('input[type="password"]').nth(1).fill('motdepasse-e2e');
	await page.click('button[type="submit"]');
	await see(page, 'Prépare ton prochain entretien');
}

async function writtenJury(page) {
	console.log("1) Choix d'un jury...");
	await prepare(page);
	await see(page, 'Choisis qui sera en face de toi');
	check(await button(page, "Commencer à l'écrit").isDisabled(), "Personne n'est choisi d'avance.");
	await pick(page, 'Jade');
	await see(page, "Jade t'attend");
	for (const name of ['Marc', 'Claire', 'Léa']) await pick(page, name);
	await see(page, "Jade, Marc, Claire et Léa t'attendent");
	await see(page, 'Jury de 4 personnes');
	await shot(page, '1-choix-quatre');
	await pick(page, 'Jade');
	await pick(page, 'Léa');
	await pick(page, 'Marc');
	await see(page, "Claire t'attend");
	await see(page, 'Tête-à-tête');
	await pick(page, 'Marc');
	await see(page, "Claire et Marc t'attendent");
	await shot(page, '1-choix');

	console.log("2) Entretien a l'ecrit devant le jury...");
	await button(page, "Commencer à l'écrit").click();
	await page.waitForURL(/\/interview\//);
	await see(page, 'Entretien devant un jury');
	await see(page, 'Attend ta réponse');
	let answered = 0;
	for (const text of [CONCRETE, VAGUE, CONCRETE, CONCRETE, CONCRETE, CONCRETE]) {
		await page.fill('textarea', text);
		await button(page, 'Envoyer').click();
		await page.waitForFunction(
			(count) => document.querySelectorAll('[role="log"] img').length > count && !document.querySelector('[role="log"] [role="status"]'),
			++answered
		);
		if (answered === 2) {
			await see(page, 'rebondit sur ta réponse');
			await shot(page, '2-ecrit');
		}
	}
	console.log('   -> le candidat pose ses questions, puis le jury dit au revoir');
	await see(page, 'Tes questions au jury');
	await page.fill('textarea', 'Combien de personnes compte l’équipe ?');
	await button(page, 'Envoyer').click();
	await see(page, 'As-tu une autre question ?');
	await shot(page, '2-tes-questions');
	await button(page, "Je n'ai pas d'autre question").click();
	await see(page, 'au revoir !');
	await see(page, 'Claire et Marc ont chacun leur avis.');
	await shot(page, '2-au-revoir');

	console.log('3) Bilan du jury...');
	await button(page, 'Voir le bilan du jury').click();
	await page.waitForURL(/\/summary\//);
	await see(page, 'Ce qui les a départagés');
	check((await page.getByText('Ce qui a plu').count()) === 2, 'Il faut un avis par recruteur.');
	await shot(page, '3-bilan');
	await button(page, 'Transcript complet').click();
	await page.getByText(VAGUE, { exact: true }).waitFor();
}

/** @param {{people: string[], label: string}} options */
async function visio(page, { people, label }) {
	const jury = people.length > 1;
	console.log(`4) Visio, ${label}...`);
	await prepare(page);
	for (const name of people) await pick(page, name);
	await button(page, 'Commencer en visio').click();
	await page.waitForURL(/mode=visio/);
	await see(page, `en visio`);
	check(await button(page, 'Rejoindre la visio').isDisabled(), 'Le micro est obligatoire.');
	await shot(page, `4-attente-${label}`);
	await button(page, 'Allumer mon micro').click();
	await button(page, 'Micro allumé').waitFor();
	await button(page, 'Allumer ma caméra').click();
	await page.locator('video').waitFor();
	await button(page, 'Rejoindre la visio').click();
	await see(page, 'Visio avec');
	await see(page, 'Te parle');
	await see(page, `Bonjour, ici ${people[0]}`);
	await shot(page, `5-appel-${label}`);

	await see(page, 'Question 2 sur 5');
	const second = people[1] ?? people[0];
	await see(page, `${second} pose la question 2.`);
	await see(page, `${second} te parle`);
	const heights = await page.evaluate(() => {
		const height = (selector) => document.querySelector(selector)?.getBoundingClientRect().height ?? 0;
		return { me: height('video'), recruiter: height('img[alt$="à l\'écran"]') };
	});
	check(!jury || heights.me > heights.recruiter * 1.5, `La caméra du candidat doit être la plus grande : ${JSON.stringify(heights)}`);
	await shot(page, `6-appel-${label}`);

	await button(page, 'Cacher le texte').click();
	await see(page, 'Le texte est caché.');
	await button(page, 'Afficher le texte').click();
	await button(page, 'Caméra').click();
	await see(page, 'Ta caméra est éteinte');
	await button(page, 'Micro').click();
	await see(page, 'Ton micro est coupé');
	await button(page, 'Micro coupé').click();
	await button(page, 'Répéter').click();
	await see(page, 'te parle');

	await button(page, 'Raccrocher').click();
	await see(page, 'Tes réponses sont gardées');
	check((await page.locator('video').count()) === 0, 'La caméra doit être éteinte après avoir raccroché.');
	await shot(page, `7-raccroche-${label}`);
	await button(page, "Continuer à l'écrit").click();
	await see(page, `${second} pose la question 2.`);

	console.log('   -> reprise de la visio jusqu\'a la fin');
	await button(page, 'Passer en visio').click();
	await button(page, 'Allumer mon micro').click();
	await button(page, 'Rejoindre la visio').click();
	await page.getByText('À toi de poser tes questions').waitFor({ timeout: 90000 });
	await shot(page, `8-tes-questions-${label}`);
	await see(page, "Dis au revoir, l'appel va se fermer tout seul");
	await shot(page, `8-au-revoir-${label}`);
	// Raccrocher pendant l'au revoir : l'entretien est bien termine, il n'y a rien a reprendre.
	if (!jury) await button(page, 'Raccrocher').click();
	await page.getByRole('heading', { name: "L'entretien est terminé" }).waitFor({ timeout: 90000 });
	await shot(page, `8-fin-${label}`);
	await button(page, jury ? 'Voir le bilan du jury' : 'Voir le bilan').click();
	await page.waitForURL(/\/summary\//);
	await see(page, jury ? 'Ce qui les a départagés' : 'La réponse à retravailler');
	await shot(page, `9-bilan-${label}`);
}

const browser = await chromium.launch({
	args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream', '--autoplay-policy=no-user-gesture-required']
});
try {
	const viewport = process.env.E2E_WIDTH ? { width: Number(process.env.E2E_WIDTH), height: 844 } : { width: 1280, height: 800 };
	const page = await browser.newPage({ viewport });
	page.setDefaultTimeout(20000);
	page.on('pageerror', (err) => {
		console.error('ERREUR DANS LA PAGE :', err.message);
		process.exitCode = 1;
	});
	await signUp(page);
	try {
		await writtenJury(page);
		await visio(page, { people: ['Claire', 'Marc'], label: 'jury' });
		await visio(page, { people: ['Léa', 'Marc', 'Jade'], label: 'trois' });
		await visio(page, { people: ['Jade', 'Claire', 'Léa', 'Marc'], label: 'quatre' });
		await visio(page, { people: ['Claire'], label: 'seul' });
	} catch (err) {
		await shot(page, 'echec');
		throw err;
	}
	console.log('\nE2E JURY TEST OK');
} catch (err) {
	console.error('E2E JURY TEST FAILED:', err);
	process.exitCode = 1;
} finally {
	await browser.close();
}
