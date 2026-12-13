import {readFileSync} from "node:fs";

import {
    validateArchitecture
} from "../observatory/spatial/js/validate-architecture.js";

const root = new URL(
    "../observatory/shared/",
    import.meta.url
);

const load = name => JSON.parse(
    readFileSync(new URL(name,root),"utf8")
);

const world = load("world-v3.json");
const index = load("index.json");

const manuscripts = new Map(
    index.map(entry => [entry.id,entry])
);

const result = validateArchitecture(
    world.rooms,
    manuscripts
);

console.log(JSON.stringify({
    rooms:result.checkedRooms,
    interactive_objects:result.checkedObjects,
    bookshelves:result.checkedShelves,
    manuscript_placements:result.checkedManuscripts,
    conservation_errors:result.conservationErrors,
    inaccessible_objects:
        result.errors.length-result.conservationErrors,
    passed:result.passed
},null,2));

if (!result.passed) {
    console.error(result.errors.slice(0,20));
    process.exitCode = 1;
}
