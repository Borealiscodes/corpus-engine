import {buildArchitecture} from "./architecture.js";

export function validateArchitecture(
    rooms,
    manuscripts
) {
    const errors = [];

    let checkedRooms = 0;
    let checkedObjects = 0;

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

        checkedRooms++;
    }

    return {
        checkedRooms,
        checkedObjects,
        errors,
        passed:errors.length === 0
    };
}
