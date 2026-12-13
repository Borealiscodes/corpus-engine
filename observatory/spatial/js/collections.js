function features(entry) {
    const result=new Map();

    for(const [field,weight] of [
        ["programmes",5],
        ["structural_concepts",3],
        ["domains",1]
    ]) {
        for(const label of entry?.[field] || []) {
            result.set(`${field}:${label}`,weight);
        }
    }

    return result;
}

function affinity(a,b) {
    let shared=0;
    let total=0;

    const keys=new Set([
        ...a.keys(),
        ...b.keys()
    ]);

    for(const key of keys) {
        const x=a.get(key)||0;
        const y=b.get(key)||0;

        shared+=Math.min(x,y);
        total+=Math.max(x,y);
    }

    return total ? shared/total : 0;
}

function shelfTitle(ids,manuscripts,fallback) {
    const counts=new Map();

    for(const id of ids) {
        const entry=manuscripts.get(id);

        for(const [field,weight] of [
            ["programmes",5],
            ["structural_concepts",3],
            ["domains",1]
        ]) {
            for(const label of entry?.[field] || []) {
                const current=counts.get(label) || {
                    count:0,
                    score:0
                };

                current.count++;
                current.score+=weight;

                counts.set(label,current);
            }
        }
    }

    const ranked=[...counts.entries()]
        .filter(([,value])=>
            value.count>=Math.ceil(ids.length/2)
        )
        .sort((a,b)=>
            b[1].score-a[1].score ||
            a[0].localeCompare(b[0])
        );

    return ranked[0]?.[0] || fallback;
}

export function composeShelves(
    room,
    manuscripts,
    capacity=6
) {
    const ids=[...new Set(
        room.display_manuscripts ||
        room.manuscripts
    )];

    const exhibitions=new Set(
        room.exhibitions || []
    );

    const remaining=new Set(ids);

    const vectors=new Map(
        ids.map(id=>[
            id,
            features(manuscripts.get(id))
        ])
    );

    const shelves=[];

    while(remaining.size) {
        const seed=remaining.values().next().value;

        remaining.delete(seed);

        const members=[seed];

        while(
            members.length<capacity &&
            remaining.size
        ) {
            let best=null;
            let bestScore=-Infinity;

            for(const candidate of remaining) {
                const score=members.reduce(
                    (sum,id)=>
                        sum+affinity(
                            vectors.get(id),
                            vectors.get(candidate)
                        ),
                    0
                )/members.length;

                if(score>bestScore) {
                    best=candidate;
                    bestScore=score;
                }
            }

            members.push(best);
            remaining.delete(best);
        }

        const number=shelves.length+1;

        const title=shelfTitle(
            members,
            manuscripts,
            "General collection"
        );

        shelves.push({
            type:"shelf",
            id:`${room.id}:shelf:${number}`,
            number,
            title,
            label:`${title} · ${members.length} books`,
            manuscripts:members,
            exhibition:members.every(
                id=>exhibitions.has(id)
            ),
            exhibitions:members.filter(
                id=>exhibitions.has(id)
            )
        });
    }

    return shelves;
}
