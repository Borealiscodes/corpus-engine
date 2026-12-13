export function browseShelf(
    shelf,
    manuscripts,
    inspect
) {
    const $=id=>document.getElementById(id);

    const exhibitions=new Set(
        shelf.exhibitions || []
    );

    $("title").textContent=shelf.title;

    $("content").textContent=
        `${shelf.manuscripts.length} manuscripts · `+
        `Shelf ${shelf.number}`;

    const directory=$("directory");

    directory.replaceChildren();

    for(const id of shelf.manuscripts) {
        const entry=manuscripts.get(id);

        if(!entry) continue;

        const button=document.createElement("button");

        button.className="shelf-entry";

        const title=document.createElement("strong");
        title.textContent=entry.title;

        const metadata=document.createElement("small");

        metadata.textContent=[
            entry.date,
            exhibitions.has(id)
                ? "Exhibition"
                : "Collection",
            ...(entry.programmes || [])
        ].filter(Boolean).join(" · ");

        button.append(title,metadata);

        button.onclick=()=>inspect({
            type:"book",
            id,
            label:entry.title,
            shelf
        });

        directory.append(button);
    }

    if(!$("reader").open)
        $("reader").showModal();
}
