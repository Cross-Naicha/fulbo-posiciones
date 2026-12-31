// Render shared navigation, floating menu and footer into their existing HTML containers.
(() => {
  const { routes, routeLabels, navigation, floating, footer } = globalThis.Fulbo.config;

  const create = (tag, className, text) => {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
  };
  const link = (route, label, className, description = routeLabels[route]) => {
    const a = create('a', className, label);
    a.href = route === 'current' ? location.href : routes[route];
    if (description) a.setAttribute('aria-label', description);
    return a;
  };

  for (const node of document.querySelectorAll('[data-fulbo-nav]')) {
    const variant = navigation[node.dataset.fulboNav];
    if (!variant) continue;
    const scroll = create('div', 'nav-scroll');
    for (const [route, label, active] of variant) {
      const a = link(route, label, active ? 'nav-item active' : 'nav-item');
      if (active) a.setAttribute('aria-current', 'true');
      scroll.append(a);
    }
    node.replaceChildren(scroll);
  }

  for (const node of document.querySelectorAll('[data-fulbo-fab]')) {
    const variant = floating[node.dataset.fulboFab];
    if (!variant) continue;
    const menu = create('div', 'chiqui-menu-list');
    menu.id = 'fabItems';
    const up = create('button', 'chiqui-circle-mini', variant.scrollLabel || '▲');
    up.type = 'button';
    up.id = 'btnScrollUp';
    up.setAttribute('aria-label', 'Subir al inicio');
    if (variant.titles) up.title = 'Subir';
    menu.append(up);
    for (const [route, label, description] of variant.links) {
      const a = link(route, label, 'chiqui-circle-mini', description);
      if (variant.titles) a.title = route === 'generador' ? 'Armador' : description;
      menu.append(a);
    }
    const button = create('button', 'chiqui-circle-main', '+');
    button.id = 'btnFabMain';
    button.type = 'button';
    button.setAttribute('aria-label', 'Menú rápido');
    button.setAttribute('aria-controls', 'fabItems');
    button.setAttribute('aria-expanded', 'false');
    node.replaceChildren(menu, button);
  }

  for (const node of document.querySelectorAll('[data-fulbo-footer]')) {
    const variant = node.dataset.fulboFooter;
    if (variant === 'admin-link') {
      node.replaceChildren(link('cargarResultados', '©', 'enlace-secreto'), document.createTextNode(' ' + footer.text));
    } else if (variant === 'salon') {
      node.replaceChildren(create('div', 'footer-content', '© ' + footer.text));
    } else if (variant === 'copyright') {
      node.textContent = '© ' + footer.text;
    } else if (variant === 'legacy') {
      node.textContent = '© ' + footer.legacyText;
    } else if (variant === 'prode') {
      node.textContent = footer.prodeText;
    } else if (variant === 'admin') {
      node.textContent = '© ' + footer.adminText;
    } else {
      node.textContent = footer.text;
    }
  }
})();
