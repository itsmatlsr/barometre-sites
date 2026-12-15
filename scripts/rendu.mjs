// Outils communs aux scripts Playwright pour lire un écran tel qu'il est rendu (lecture seule, aucun clic).
//
// - renvoiVersAccueil : l'adresse demandée n'était pas l'accueil mais la page finale l'est. Cas constaté le 15/12 :
//   des thèmes Shopify renvoient /cart vers /?cart=true (script location.href) et affichent le panier dans un tiroir
//   par-dessus l'accueil ; mesurer la page reviendrait à noter l'accueil sous le nom de l'écran demandé.
// - tiroirPanierVisible : un tiroir de panier est-il affiché (élément visible dont l'identifiant ou la classe parle de
//   panier et dont le texte en parle aussi) ? Renvoie un court extrait de son texte, ou null.
// - texteRendu : attend que le réseau se calme (contenu injecté par une application tierce) puis renvoie le texte de
//   la zone principale ET des cadres visibles (formulaire de contact, retours, FAQ hébergés par une application).

/** Chemin sans le préfixe de langue (/fr, /en-gb) ni la barre finale : « / » pour l'accueil. */
export function cheminSansLangue(url) {
  const p = new URL(url).pathname.replace(/^\/[a-z]{2}(-[a-z]{2})?(?=\/|$)/i, '').replace(/\/+$/, '');
  return p || '/';
}

/** Vrai si l'écran demandé n'est pas l'accueil mais que la page finale, sur le même site, est l'accueil. */
export function renvoiVersAccueil(demandee, finale) {
  if (!finale || new URL(finale).host !== new URL(demandee).host) return false;
  return cheminSansLangue(demandee) !== '/' && cheminSansLangue(finale) === '/';
}

/** Extrait du texte d'un tiroir de panier visible, ou null. */
export async function tiroirPanierVisible(page) {
  return page.evaluate(() => {
    const visible = el => {
      const r = el.getBoundingClientRect(), s = getComputedStyle(el);
      return r.width > 150 && r.height > 150 && r.right > 0 && r.left < innerWidth && r.bottom > 0 && r.top < innerHeight
        && s.visibility !== 'hidden' && s.display !== 'none' && Number(s.opacity) > 0.1;
    };
    const cand = [...document.querySelectorAll('cart-drawer, [id*=cart i], [class*=cart-drawer i], [class*=cartdrawer i], [class*=mini-cart i], [data-cart-drawer], [class*=panier i]')]
      .filter(el => !/^(A|BUTTON|FORM|INPUT|SCRIPT|STYLE|LINK)$/.test(el.tagName) && el !== document.body && visible(el))
      .filter(el => /panier|cart|bag|commande|paiement|checkout/i.test(el.innerText || ''));
    return cand.length ? cand[0].innerText.replace(/\s+/g, ' ').trim().slice(0, 120) : null;
  });
}

/** Texte de la zone principale et des cadres visibles, une fois le réseau calme (15 s au plus). */
export async function texteRendu(page, { selecteur = 'main', attente = 15000 } = {}) {
  await page.waitForLoadState('networkidle', { timeout: attente }).catch(() => {});
  const lire = async () => {
    let t = await page.evaluate(s => (document.querySelector(s) || document.body).innerText.replace(/[ \t]+/g, ' ').trim(), selecteur);
    for (const f of page.frames()) {
      if (f === page.mainFrame()) continue;
      const boite = await f.frameElement().then(el => el.boundingBox()).catch(() => null);
      if (!boite || boite.height < 80 || boite.width < 150) continue;  // pixels de mesure, cadres cachés
      const tf = await f.evaluate(() => document.body?.innerText.replace(/[ \t]+/g, ' ').trim() || '').catch(() => '');
      if (tf.length > 20) t += `\n\n[contenu d'un cadre ${new URL(f.url()).host}]\n${tf}`;
    }
    return t;
  };
  // une application peut remplir son cadre après le calme du réseau : relire jusqu'à ce que le texte ne grandisse plus
  let t = await lire();
  for (let i = 0; i < 4; i++) {
    await new Promise(ok => setTimeout(ok, 1500));
    const u = await lire();
    if (u.length <= t.length) break;
    t = u;
  }
  return t;
}
