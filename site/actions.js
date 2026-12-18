'use strict';
const group = document.querySelector('.pills');
const filters = [...group.querySelectorAll('button')];
const rows = [...document.querySelectorAll('.role')];
const count = document.getElementById('count');
group.hidden = false;
for (const button of filters) button.addEventListener('click', () => {
    const tag = button.dataset.filter;
    for (const other of filters) other.setAttribute('aria-pressed', String(button === other));
    let visible = 0;
    for (const row of rows) {
        row.hidden = tag !== 'all' && !row.dataset.tags.split(' ').includes(tag);
        if (!row.hidden) visible++;
    }
    count.textContent = visible + ' / ' + rows.length;
});
const copy = document.querySelector('.copy');
if (navigator.clipboard && window.isSecureContext) {
    copy.hidden = false;
    let timer;
    copy.addEventListener('click', async () => {
        const code = document.querySelector('pre code');
        let ok = true;
        try { await navigator.clipboard.writeText(code.textContent); }
        catch {
            ok = false;
            const range = document.createRange();
            range.selectNodeContents(code);
            window.getSelection().removeAllRanges();
            window.getSelection().addRange(range);
        }
        copy.textContent = ok ? copy.dataset.done : copy.dataset.select;
        clearTimeout(timer);
        timer = setTimeout(() => {copy.textContent = copy.dataset.default;}, 3200);
    });
}
for (const el of document.querySelectorAll('.langs a')) {
    el.addEventListener('click', () => {el.hash = location.hash;});
}
