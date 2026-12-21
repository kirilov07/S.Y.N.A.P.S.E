/** Споделени персонални имена на аромати (per-account от API). */
window.SynapseAromas = (function () {
  const DEFAULT = {
    1: 'Lavender', 2: 'Lemon', 3: 'Frankincense', 4: 'Peppermint',
    5: 'Rose', 6: 'Eucalyptus', 7: 'Grapefruit', 8: 'Cinnamon', 9: 'Вентилатор'
  };
  let map = { ...DEFAULT };

  async function load() {
    try {
      const r = await fetch('/api/user/aromas');
      if (!r.ok) return;
      const d = await r.json();
      map = { ...DEFAULT, ...d.aromas, 9: 'Вентилатор' };
    } catch (_) {}
  }

  function get(id) {
    return map[id] || DEFAULT[id] || `Diffuser ${id}`;
  }

  function all() {
    return { ...map };
  }

  async function save(diffuserId, customName) {
    const r = await fetch('/api/user/aromas', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ diffuser_id: diffuserId, custom_name: customName })
    });
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || 'Грешка при запазване');
    if (d.aromas) map = { ...DEFAULT, ...d.aromas, 9: 'Вентилатор' };
    return map;
  }

  return { load, get, all, save, DEFAULT };
})();
