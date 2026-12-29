// Tri et filtre des produits. Sans JavaScript, toute la liste reste visible.
const outils = document.querySelector('.outils');
if (outils) {
  const liste = document.querySelector('.produits');
  const cartes = [...liste.children];
  outils.hidden = false;
  outils.addEventListener('change', () => {
    const matiere = outils.querySelector('[name=matiere]').value;
    const tri = outils.querySelector('[name=tri]').value;
    cartes.forEach(c => { c.hidden = Boolean(matiere) && c.dataset.matiere !== matiere; });
    const ordre = tri ? [...cartes].sort((a, b) => (a.dataset.prix - b.dataset.prix) * (tri === 'asc' ? 1 : -1)) : cartes;
    liste.append(...ordre);
  });
}
