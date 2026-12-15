// Convertit les rapports HTML du baromètre (scripts/generer_rapports.py) en PDF A4, dans Chromium (Playwright).
// Usage : node scripts/rapports_pdf.mjs resultats/rapports-<date>
// Aucun site mesuré n'est contacté : seules les polices (Google Fonts) sont chargées ; sans réseau, les polices de secours servent.
import { chromium } from 'playwright';
import { readdirSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { pathToFileURL, fileURLToPath } from 'node:url';

const racine = fileURLToPath(new URL('..', import.meta.url));
const dossier = resolve(racine, process.argv[2] || '');
const fichiers = readdirSync(dossier).filter(f => f.endsWith('.html'));
if (!fichiers.length) { console.error(`Aucun rapport HTML dans ${dossier}`); process.exit(2); }

const nav = await chromium.launch();
const page = await nav.newPage();
await page.route('**/*', r => {
  const u = r.request().url();
  return (u.startsWith('file:') || u.includes('fonts.googleapis.com') || u.includes('fonts.gstatic.com')) ? r.continue() : r.abort();
});
for (const f of fichiers) {
  await page.goto(pathToFileURL(join(dossier, f)).href, { waitUntil: 'networkidle' });
  await page.evaluate(() => document.fonts.ready);
  // Pagination puis numéros du sommaire. Une <section class="page"> = une page A4 ; dans une section marquée
  // data-suite, les fiches (.regle, .fiche) qui débordent passent sur une page « suite » créée ici,
  // d'après la hauteur réelle du texte. Le sommaire reçoit ensuite le numéro de page de chaque titre.
  await page.emulateMedia({ media: 'print' });
  const trop = await page.evaluate(() => {
    const m = document.createElement('div');
    m.style.cssText = 'position:absolute;height:297mm;width:1px;visibility:hidden';
    document.body.appendChild(m);
    const h = m.getBoundingClientRect().height; m.remove();
    const deborde = sec => sec.scrollHeight > h + 1;
    for (let sec = document.querySelector('section.page'); sec; sec = sec.nextElementSibling) {
      if (!sec.dataset.suite || !deborde(sec)) continue;
      const blocs = [...sec.children].filter(c => c.matches('.regle, .fiche'));
      const suite = sec.cloneNode(false);
      suite.removeAttribute('id');
      suite.appendChild(sec.querySelector('.bandeau').cloneNode(true));
      const t = document.createElement('h3'); t.textContent = sec.dataset.suite; suite.appendChild(t);
      sec.after(suite);
      while (deborde(sec) && blocs.length > 1) t.after(blocs.pop());
      if (suite.children.length === 2) suite.remove();
    }
    const debut = {}, longues = [];
    let n = 1;
    for (const sec of document.querySelectorAll('section.page')) {
      for (const el of sec.querySelectorAll('[id]')) debut[el.id] = n;
      if (deborde(sec)) longues.push(n);
      n += 1;
    }
    for (const li of document.querySelectorAll('[data-ref]')) {
      const pg = li.querySelector('.pg');
      if (pg && debut[li.dataset.ref]) pg.textContent = debut[li.dataset.ref];
    }
    return longues;
  });
  if (trop.length) console.warn(`  ${f} : texte qui déborde de la page, pages ${trop.join(', ')}`);
  const pdf = join(dossier, f.replace(/\.html$/, '.pdf'));
  await page.pdf({
    path: pdf, format: 'A4', printBackground: true, preferCSSPageSize: true,
    displayHeaderFooter: true, headerTemplate: '<span></span>',
    footerTemplate: '<div style="width:100%;font:8px Helvetica,Arial,sans-serif;color:#8a9aa3;padding:0 18mm;display:flex;justify-content:flex-end"><span class="pageNumber"></span></div>',
    margin: { top: '0', bottom: '0', left: '0', right: '0' },
  });
  console.log(`  ${f.replace(/\.html$/, '.pdf')}`);
}
await nav.close();
