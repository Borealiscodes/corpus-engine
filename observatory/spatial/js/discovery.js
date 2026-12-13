import {
    nearestManuscript
} from "./navigation.js";

export class Discovery {
    constructor(options) {
        this.options=options;

        this.dialog=document.createElement("dialog");
        this.dialog.id="manuscript-discovery";

        const heading=document.createElement("h2");
        heading.textContent="Find a manuscript";

        this.input=document.createElement("input");
        this.input.type="search";
        this.input.placeholder=
            "Title, programme, concept or discipline";
        this.input.autocomplete="off";
        this.input.setAttribute(
            "aria-label","Search manuscripts"
        );

        this.status=document.createElement("p");

        this.results=document.createElement("div");
        this.results.className="discovery-results";

        const close=document.createElement("button");
        close.textContent="Return to library";
        close.onclick=()=>this.dialog.close();

        this.dialog.append(
            heading,
            this.input,
            this.status,
            this.results,
            close
        );

        document.body.append(this.dialog);

        this.index=[...options.manuscripts.values()]
            .map(entry=>({
                entry,
                text:[
                    entry.title,
                    entry.date,
                    ...(entry.programmes || []),
                    ...(entry.structural_concepts || []),
                    ...(entry.domains || [])
                ].join(" ")
                    .normalize("NFKC")
                    .toLowerCase()
            }));

        this.input.addEventListener(
            "input",
            ()=>this.search()
        );

        this.dialog.addEventListener(
            "close",
            ()=>options.clearKeys()
        );
    }

    get active() {
        return this.dialog.open;
    }

    open() {
        if(this.active) return;

        if(document.pointerLockElement)
            document.exitPointerLock();

        this.options.clearKeys();
        this.dialog.showModal();
        this.input.focus();
        this.input.select();
        this.search();
    }

    search() {
        const tokens=this.input.value
            .normalize("NFKC")
            .toLowerCase()
            .trim()
            .split(/\s+/)
            .filter(Boolean);

        const matches=this.index.filter(
            item=>tokens.every(
                token=>item.text.includes(token)
            )
        );

        this.status.textContent=
            `${matches.length.toLocaleString()} manuscripts`+
            (matches.length>40
                ? " · showing first 40"
                : "");

        this.results.replaceChildren();

        for(const {entry} of matches.slice(0,40)) {
            const row=document.createElement("article");

            const title=document.createElement("h3");
            title.textContent=entry.title;

            const metadata=document.createElement("p");

            metadata.textContent=[
                entry.date,
                ...(entry.programmes || []),
                ...(entry.structural_concepts || [])
            ].filter(Boolean).join(" · ");

            const read=document.createElement("button");
            read.textContent="Read";

            read.onclick=()=>{
                this.dialog.close();

                this.options.inspect({
                    type:"book",
                    id:entry.id,
                    label:entry.title
                });
            };

            const visit=document.createElement("button");
            visit.textContent="Visit nearest shelf";

            visit.onclick=()=>{
                const result=nearestManuscript(
                    this.options.rooms,
                    this.options.currentRoom().id,
                    entry.id
                );

                if(!result) {
                    this.status.textContent=
                        "No reachable manuscript placement.";
                    return;
                }

                this.dialog.close();

                this.options.enterRoom(result.room);
                this.options.focusBook(entry.id);
            };

            row.append(
                title,metadata,read,visit
            );

            this.results.append(row);
        }
    }
}
