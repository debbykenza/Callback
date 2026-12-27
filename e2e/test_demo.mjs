// Test navigateur de la demo sans compte. Memes preparatifs que test_flow.mjs, puis :
//   node e2e/test_demo.mjs
// Avec SHOTS=dossier, enregistre une capture de chaque etape (ordinateur et telephone).

import { chromium } from 'playwright';

const WEB_URL = process.env.E2E_WEB_URL ?? 'http://localhost:5173';
const SHOTS = process.env.SHOTS;

async function run(browser, home, viewport, name) {
	const page = await browser.newPage({ viewport });
	page.setDefaultTimeout(60000);
	const problems = [];
	page.on('pageerror', (err) => problems.push(err.message));

	const step = async (label) => {
		const overflow = await page.evaluate(
			() => document.documentElement.scrollWidth - document.documentElement.clientWidth
		);
		if (overflow > 0) problems.push(`${name}/${label} : la page deborde de ${overflow}px`);
		if (SHOTS) await page.screenshot({ path: `${SHOTS}/${name}-${label}.png`, fullPage: label !== 'accueil' });
	};
	const send = async (content) => {
		if (content) await page.fill('textarea', content);
		await page.click('button:has-text("Envoyer")');
	};

	await page.goto(WEB_URL + home);
	await page.waitForLoadState('networkidle');
	await step('accueil');
	await page.locator('a[href="/demo"]').first().click();
	await page.click('button:has-text("Commencer la démo")', { trial: true });
	await step('presentation');
	await page.click('button:has-text("Commencer la démo")');
	await page.click("text=Utiliser une réponse d'exemple");
	await send();
	await page.waitForSelector('text=Question 2 sur 3');
	await send("Oui, j'ai déjà fait ça.");
	await page.waitForSelector('text=Question 3 sur 3');
	await page.getByText('Relance', { exact: true }).waitFor();
	await step('entretien');
	await send("Le graphiste avait trois semaines de retard. J'ai revu le planning avec le client et le site est sorti à la date prévue.");
	await page.waitForSelector('text=Ta fiche');
	await page.waitForSelector('text=À travailler');
	await step('fiche');
	await page.click('button:has-text("Refaire la démo")');
	await page.waitForSelector('text=Question 1 sur 3');
	await page.close();
	if (problems.length) throw new Error(problems.join('\n'));
	console.log(`OK ${name} depuis ${home}`);
}

const browser = await chromium.launch();
try {
	await Promise.all([
		run(browser, '/landing2', { width: 1280, height: 800 }, 'ordinateur'),
		run(browser, '/landing', { width: 390, height: 844 }, 'telephone')
	]);
	console.log('\nDEMO E2E OK');
} catch (err) {
	console.error('DEMO E2E FAILED:', err);
	process.exitCode = 1;
} finally {
	await browser.close();
}
