import {buildArchitecture} from "./architecture.js";

export function validateArchitecture(
    rooms,
    manuscripts
) {
    const errors = [];

    let checkedRooms = 0;
    let checkedObjects = 0;
    let checkedShelves = 0;
    let checkedManuscripts = 0;
    let conservationErrors = 0;


    for (const room of Object.values(rooms)) {
        const architecture = buildArchitecture(
            room,rooms,manuscripts
        );

        const {grid,spawn,objects} = architecture;

        const start = [
            Math.floor(spawn.x),
            Math.floor(spawn.y)
        ];

        const queue = [start];
        const visited = new Set([
            start.join(",")
        ]);

        let cursor = 0;

        while (cursor < queue.length) {
            const [x,y] = queue[cursor++];

            for (const [dx,dy] of [
                [1,0],[-1,0],[0,1],[0,-1]
            ]) {
                const nx=x+dx;
                const ny=y+dy;
                const key=`${nx},${ny}`;

                if (grid[ny]?.[nx] !== 0)
                    continue;

                if (visited.has(key))
                    continue;

                visited.add(key);
                queue.push([nx,ny]);
            }
        }

        for (const object of objects) {
            checkedObjects++;

            const x = Math.floor(object.x);
            const y = Math.floor(object.y);

            const accessible = [
                [x+1,y],
                [x-1,y],
                [x,y+1],
                [x,y-1]
            ].some(([nx,ny]) =>
                visited.has(`${nx},${ny}`)
            );

            if (!accessible) {
                errors.push({
                    room:room.id,
                    object:object.id,
                    label:object.label
                });
            }
        }

        const expected=new Set(
            room.display_manuscripts ||
            room.manuscripts
        );

        const actual=new Map();

        for(const object of objects) {
            if(object.type!=="shelf") continue;

            checkedShelves++;

            for(const id of object.manuscripts) {
                checkedManuscripts++;

                actual.set(
                    id,
                    (actual.get(id)||0)+1
                );
            }
        }

        for(const id of expected) {
            if(actual.get(id)!==1) {
                conservationErrors++;

                errors.push({
                    room:room.id,
                    manuscript:id,
                    reason:"Missing or duplicate placement"
                });
            }
        }

        for(const id of actual.keys()) {
            if(!expected.has(id) ||
               !manuscripts.has(id)) {
                conservationErrors++;

                errors.push({
                    room:room.id,
                    manuscript:id,
                    reason:"Unexpected manuscript"
                });
            }
        }

        checkedRooms++;
    }

    return {
        checkedRooms,
        checkedObjects,
        checkedShelves,
        checkedManuscripts,
        conservationErrors,
        errors,
        passed:errors.length === 0
    };
}
