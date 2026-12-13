export function neighbours(rooms,id) {
    const room = rooms[id];

    if (!room) return [];

    return [...new Set([
        ...room.doors,
        ...(room.parent ? [room.parent] : [])
    ])].filter(destination => rooms[destination]);
}

export function shortestPath(rooms,start,goal) {
    if (!rooms[start] || !rooms[goal])
        return null;

    const queue = [start];
    const previous = new Map([[start,null]]);

    let cursor = 0;

    while (cursor < queue.length) {
        const current = queue[cursor++];

        if (current === goal) {
            const path = [];
            let node = goal;

            while (node !== null) {
                path.push(node);
                node = previous.get(node);
            }

            return path.reverse();
        }

        for (const next of neighbours(rooms,current)) {
            if (previous.has(next)) continue;

            previous.set(next,current);
            queue.push(next);
        }
    }

    return null;
}

export function manuscriptLocations(rooms,id) {
    return Object.values(rooms)
        .filter(room => (room.display_manuscripts || room.manuscripts).includes(id))
        .map(room => room.id);
}

export function nearestManuscript(
    rooms,
    start,
    manuscriptId
) {
    if (!rooms[start]) return null;

    const queue = [start];
    const previous = new Map([[start,null]]);

    let cursor = 0;

    while (cursor < queue.length) {
        const current = queue[cursor++];

        if (
            (rooms[current].display_manuscripts || rooms[current].manuscripts)
                .includes(manuscriptId)
        ) {
            const path = [];
            let node = current;

            while (node !== null) {
                path.push(node);
                node = previous.get(node);
            }

            return {
                room:current,
                path:path.reverse()
            };
        }

        for (const next of neighbours(rooms,current)) {
            if (previous.has(next)) continue;

            previous.set(next,current);
            queue.push(next);
        }
    }

    return null;
}
