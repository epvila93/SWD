/** Visor de fotos: abre la imagen grande sin salir de la galería. Sin JavaScript, el enlace abre la foto. */
document.addEventListener("click", (event) => {
    const link = event.target.closest(".swd-site a[data-swd-photo]");
    if (!link || document.body.classList.contains("editor_enable") || event.ctrlKey || event.metaKey) {
        return;
    }
    event.preventDefault();
    const links = [...document.querySelectorAll(".swd-site a[data-swd-photo]")];
    const dialog = document.querySelector("#swd_viewer");
    const image = dialog.querySelector("img");
    let index = links.indexOf(link);
    const show = (step) => {
        index = (index + step + links.length) % links.length;
        image.src = links[index].href;
        image.alt = links[index].querySelector("img").alt;
    };
    dialog.onclick = ({ target }) => {
        const step = target.closest("[data-swd-step]")?.dataset.swdStep;
        if (step) {
            show(Number(step));
        } else if (target !== image) {
            dialog.close();
        }
    };
    dialog.onkeydown = ({ key }) => {
        if (key === "ArrowRight" || key === "ArrowLeft") {
            show(key === "ArrowRight" ? 1 : -1);
        }
    };
    show(0);
    dialog.showModal();
});
