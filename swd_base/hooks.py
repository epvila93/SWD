def pre_init_hook(env):
    """Si es_US ya existe, se adopta: crearlo otra vez detendría la instalación."""
    lang = env["res.lang"].with_context(active_test=False).search([("code", "=", "es_US")], limit=1)
    if lang and not env.ref("swd_base.lang_es_us", raise_if_not_found=False):
        env["ir.model.data"].create({
            "module": "swd_base", "name": "lang_es_us", "model": "res.lang", "res_id": lang.id, "noupdate": True,
        })
