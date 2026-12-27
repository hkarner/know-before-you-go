const options = {
  original: { description: 'Original — Georgia headlines and system interface font.' },
  fraunces: { font: 'Fraunces', weight: 500, description: 'Surf heritage — soft, expressive Fraunces headlines; Atkinson Hyperlegible Next for the interface.' },
  bricolage: { font: 'Bricolage Grotesque', weight: 650, description: 'Modern surf — confident Bricolage Grotesque headlines; Atkinson Hyperlegible Next for the interface.' },
  newsreader: { font: 'Newsreader', weight: 500, description: 'Coastal editorial — refined Newsreader headlines; Atkinson Hyperlegible Next for the interface.' }
};
const buttons = Array.from(document.querySelectorAll('[data-choice]'));
const status = document.getElementById('type-caption');
let seq = 0;
async function choose(key) {
  const option = options[key];
  if (!option) return;
  const id = ++seq;
  document.body.dataset.type = key;
  for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.choice === key));
  status.textContent = option.font ? 'Loading ' + option.font + '…' : option.description;
  try {
    if (option.font) {
      if (!document.fonts) throw new Error('Font loading API unavailable');
      const loaded = await Promise.all([
        document.fonts.load(option.weight + ' 72px "' + option.font + '"'),
        document.fonts.load('400 16px "Atkinson Hyperlegible Next"'),
        document.fonts.load('700 16px "Atkinson Hyperlegible Next"')
      ]);
      if (loaded.some(faces => faces.length === 0 || faces.some(face => face.status !== 'loaded'))) throw new Error('Font unavailable');
    }
    if (id === seq) status.textContent = option.description;
  } catch {
    if (id === seq) status.textContent = 'The selected font could not be loaded. A fallback may be visible; please try again.';
  }
}
for (const button of buttons) button.addEventListener('click', () => choose(button.dataset.choice));
choose('fraunces');
