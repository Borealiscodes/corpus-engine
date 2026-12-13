import {
    neighbours,
    shortestPath,
    nearestManuscript
} from "./navigation.js";

export class ArchiveTerminal {
    constructor(options) {
        this.options = options;
        this.roomResults = [];
        this.bookResults = [];
        this.history = [];
        this.historyCursor = 0;

        this.panel = document.createElement("section");
        this.panel.id = "archive-terminal";
        this.panel.hidden = true;

        this.output = document.createElement("pre");
        this.output.className = "terminal-output";

        const form = document.createElement("form");
        form.className = "terminal-form";

        this.prompt = document.createElement("span");
        this.prompt.textContent = "icepick $ ";

        this.input = document.createElement("input");
        this.input.autocomplete = "off";
        this.input.spellcheck = false;
        this.input.setAttribute(
            "aria-label","Archive command"
        );

        form.append(this.prompt,this.input);
        this.panel.append(this.output,form);

        document.body.append(this.panel);

        form.addEventListener("submit",event => {
            event.preventDefault();

            const command = this.input.value.trim();

            if (!command) return;

            this.history.push(command);
            this.historyCursor = this.history.length;
            this.input.value = "";

            this.write("$ "+command);
            this.execute(command);
        });

        this.input.addEventListener("keydown",event => {
            if (event.key === "ArrowUp") {
                event.preventDefault();

                this.historyCursor = Math.max(
                    0,this.historyCursor-1
                );

                this.input.value =
                    this.history[this.historyCursor] || "";
            }

            if (event.key === "ArrowDown") {
                event.preventDefault();

                this.historyCursor = Math.min(
                    this.history.length,
                    this.historyCursor+1
                );

                this.input.value =
                    this.history[this.historyCursor] || "";
            }

            if (event.key === "Escape") {
                event.preventDefault();
                this.close();
            }
        });
    }

    get active() {
        return !this.panel.hidden;
    }

    open() {
        this.panel.hidden = false;

        if (document.pointerLockElement)
            document.exitPointerLock();

        this.options.clearKeys();

        if (!this.output.textContent) {
            this.write("ICEPICK RESEARCH ARCHIVE");
            this.write("Type help for available commands.");
            this.write("");
        }

        this.input.focus();
    }

    close() {
        this.panel.hidden = true;
        this.input.blur();
        this.options.clearKeys();
    }

    toggle() {
        this.active ? this.close() : this.open();
    }

    write(text="") {
        this.output.append(
            document.createTextNode(text+"\n")
        );

        this.output.scrollTop =
            this.output.scrollHeight;
    }

    execute(command) {
        const [verb,...args] = command.split(/\s+/);
        const argument = args.join(" ");
        const number = Number(argument)-1;

        const {
            rooms,
            manuscripts,
            currentRoom,
            enterRoom,
            inspect,
            entrance
        } = this.options;

        const room = currentRoom();

        const connections = neighbours(
            rooms,room.id
        );

        switch (verb.toLowerCase()) {

        case "stats": {
            const state =
                this.options.getSession().state;

            const total =
                Object.keys(rooms).length;

            this.write("EXPLORATION STATISTICS");
            this.write("");

            this.write(
                `Rooms visited: ${state.visited.length}`
            );

            this.write(
                `Total rooms: ${total}`
            );

            this.write(
                `Coverage: ${
                    (100*state.visited.length/total)
                        .toFixed(2)
                }%`
            );

            this.write(
                `Recent manuscripts: ${
                    state.reading.length
                }`
            );

            break;
        }

        case "visited": {
            const state =
                this.options.getSession().state;

            this.roomResults=state.visited
                .map(id=>rooms[id])
                .filter(Boolean)
                .reverse();

            this.roomResults.forEach((entry,i)=>{
                this.write(
                    `${i+1}. ${entry.title}`
                );
            });

            break;
        }

        case "recent": {
            const state =
                this.options.getSession().state;

            this.bookResults=state.reading
                .map(id=>manuscripts.get(id))
                .filter(Boolean);

            this.bookResults.forEach((entry,i)=>{
                this.write(
                    `${i+1}. ${entry.title}`
                );
            });

            break;
        }

        case "help":
            this.write(
`ls                 List local connections
pwd                Current room
cd N               Traverse connection N
cd ..              Return to parent
find QUERY         Search manuscript titles
rooms QUERY        Search room names
route N            Route to room result N
goto N             Travel to room result N
locate N           Locate manuscript result N
read N             Read manuscript result N
home               Return to entrance
stats              Exploration statistics
visited            Previously visited rooms
recent             Recently inspected manuscripts
clear              Clear terminal
exit               Close terminal`
            );
            break;

        case "pwd":
            this.write(room.title);
            this.write(room.id);
            break;

        case "ls":
            this.write("CONNECTIONS");

            connections.forEach((id,i) => {
                this.write(
                    `${i+1}. ${rooms[id].title}`
                );
            });

            this.write("");
            this.write("MANUSCRIPTS");

            (room.display_manuscripts || room.manuscripts).forEach((id,i) => {
                this.write(
                    `${i+1}. ${manuscripts.get(id)?.title}`
                );
            });

            this.bookResults = (room.display_manuscripts || room.manuscripts).map(
                id => manuscripts.get(id)
            );

            break;

        case "cd":
            if (argument === ".." && room.parent) {
                enterRoom(room.parent);
                this.write(currentRoom().title);
            } else if (connections[number]) {
                enterRoom(connections[number]);
                this.write(currentRoom().title);
            } else {
                this.write("Unknown connection.");
            }
            break;

        case "find": {
            const query = argument.toLowerCase();

            this.bookResults = [...manuscripts.values()]
                .filter(entry =>
                    entry.title.toLowerCase()
                        .includes(query)
                );

            this.write(
                `${this.bookResults.length} matches`
            );

            this.bookResults.slice(0,100)
                .forEach((entry,i) => {
                    this.write(
                        `${i+1}. ${entry.title}`
                    );
                });

            break;
        }

        case "rooms": {
            const query = argument.toLowerCase();

            this.roomResults = Object.values(rooms)
                .filter(entry =>
                    entry.title.toLowerCase()
                        .includes(query)
                );

            this.write(
                `${this.roomResults.length} matches`
            );

            this.roomResults.slice(0,100)
                .forEach((entry,i) => {
                    this.write(
                        `${i+1}. ${entry.title}`
                    );
                });

            break;
        }

        case "route":
        case "goto": {
            const destination =
                this.roomResults[number];

            if (!destination) {
                this.write("Unknown room result.");
                break;
            }

            const path = shortestPath(
                rooms,room.id,destination.id
            );

            if (!path) {
                this.write("No reachable route.");
                break;
            }

            this.write(
                `${path.length-1} transitions`
            );

            path.forEach((id,i) => {
                this.write(
                    `${i}. ${rooms[id].title}`
                );
            });

            if (verb.toLowerCase() === "goto")
                enterRoom(destination.id);

            break;
        }

        case "locate": {
            const entry = this.bookResults[number];

            if (!entry) {
                this.write("Unknown manuscript result.");
                break;
            }

            const result = nearestManuscript(
                rooms,room.id,entry.id
            );

            if (!result) {
                this.write("No reachable placement.");
                break;
            }

            this.write(
                `${result.path.length-1} transitions`
            );

            result.path.forEach((id,i) => {
                this.write(
                    `${i}. ${rooms[id].title}`
                );
            });

            enterRoom(result.room);
            break;
        }

        case "read": {
            const entry = this.bookResults[number];

            if (!entry) {
                this.write("Unknown manuscript result.");
                break;
            }

            this.close();

            inspect({
                type:"book",
                id:entry.id,
                label:entry.title
            });

            break;
        }

        case "home":
            enterRoom(entrance);
            this.write(currentRoom().title);
            break;

        case "clear":
            this.output.replaceChildren();
            break;

        case "exit":
            this.close();
            break;

        default:
            this.write("Unknown command. Type help.");
        }
    }
}
