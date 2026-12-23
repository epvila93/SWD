import base64

from odoo.tools.misc import file_open

MENUS = [("Home", "/"), ("About", "/about-us"), ("Services", "/services"), ("Gallery", "/gallery-projects"), ("Contact", "/contact")]
IMG = "swd_base/static/src/img/"


def post_init_hook(env):
    """Deja el sitio listo al instalar: inicio, menú, idiomas, logo y direcciones de siempre."""
    website = env["website"].search([], order="id", limit=1)
    _setup_identity(env, website)
    _setup_home(env, website)
    _setup_header(env)
    _setup_menu(env, website)


def _read_image(name):
    with file_open(IMG + name, "rb") as image:
        return base64.b64encode(image.read())


def _setup_identity(env, website):
    """Inglés para todo visitante; el español solo cuando lo elige, aunque su navegador esté en español."""
    english, spanish = env.ref("base.lang_en"), env.ref("swd_base.lang_es_us")
    _free_short_url(env, spanish)
    website.write({
        "name": website.company_id.name, "default_lang_id": english.id, "language_ids": [(6, 0, (english | spanish).ids)],
        "auto_redirect_lang": False, "logo": _read_image("logo.png"), "favicon": _read_image("favicon.png"),
    })


def _free_short_url(env, spanish):
    """La dirección en español es /es. Ese código lo trae el español de España, que aquí no se usa."""
    other = env["res.lang"].with_context(active_test=False).search([("url_code", "=", "es"), ("id", "!=", spanish.id)])
    if any(other.mapped("active")):
        return
    for lang in other:
        lang.url_code = lang.code
    spanish.url_code = "es"


def _setup_home(env, website):
    """Odoo crea su propia portada vacía por sitio: se retira para que responda la nuestra."""
    pages = env["website.page"].search([("url", "in", ("/", "/contactus"))])
    pages.filtered(lambda page: page.website_id == website and page.url == "/").unlink()
    generic = env.ref("website.homepage_page", raise_if_not_found=False)
    if generic:
        generic.write({"view_id": env.ref("swd_website.page_home").id, "is_published": True})
    pages.exists().filtered(lambda page: page.url == "/contactus").write({"is_published": False})
    env["website.rewrite"].create({"name": "Contact", "redirect_type": "301", "url_from": "/contactus", "url_to": "/contact"})


def _setup_header(env):
    """Fuera el buscador general y el teléfono de muestra de Odoo; el nuestro va junto al botón."""
    for name in ("header_search_box", "header_text_element"):
        view = env.ref(f"website.{name}", raise_if_not_found=False)
        if view:
            view.active = False


def _setup_menu(env, website):
    website.menu_id.child_id.unlink()
    for sequence, (name, url) in enumerate(MENUS):
        menu = env["website.menu"].create({
            "name": name, "url": url, "parent_id": website.menu_id.id, "website_id": website.id, "sequence": sequence * 10,
        })
        menu.with_context(lang="es_US").name = _spanish_menu()[name]


def _spanish_menu():
    """Los menús se crean por sitio al instalar, fuera del archivo de traducción."""
    return {"Home": "Inicio", "About": "Nosotros", "Services": "Servicios", "Gallery": "Galería", "Contact": "Contacto"}
