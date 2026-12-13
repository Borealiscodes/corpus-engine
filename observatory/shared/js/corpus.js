const DATA_ROOT = new URL("../", import.meta.url);

export function normalize(value) {
    return String(value ?? "")
        .normalize("NFKC")
        .toLocaleLowerCase()
        .replace(/\s+/g, " ")
        .trim();
}

export class Corpus {
    constructor(options = {}) {
        this.root = options.root || DATA_ROOT;
        this.maxBatches = options.maxBatches ?? 16;

        this.index = [];
        this.byId = new Map();
        this.batches = new Map();
        this.collections = new Map();

        this.manifest = null;
        this.world = null;
        this.ready = null;
    }

    async fetchJSON(path) {
        const url = new URL(path, this.root);
        const response = await fetch(url);

        if (!response.ok) {
            throw new Error(
                `${response.status}: ${url.pathname}`
            );
        }

        return response.json();
    }

    async initialize() {
        if (!this.ready) {
            this.ready = this.load().catch(error => {
                this.ready = null;
                throw error;
            });
        }

        await this.ready;
        return this;
    }

    async load() {
        [this.manifest, this.index] = await Promise.all([
            this.fetchJSON("manifest.json"),
            this.fetchJSON("index.json")
        ]);

        this.byId.clear();
        this.collections.clear();

        for (const entry of this.index) {
            if (this.byId.has(entry.id)) {
                throw new Error(
                    `Duplicate manuscript: ${entry.id}`
                );
            }

            this.byId.set(entry.id, entry);

            for (const field of [
                "programmes",
                "structural_concepts",
                "domains"
            ]) {
                for (const label of entry[field] || []) {
                    const key = `${field}:${label}`;

                    if (!this.collections.has(key)) {
                        this.collections.set(key, new Set());
                    }

                    this.collections.get(key).add(entry.id);
                }
            }
        }
    }

    get(id) {
        return this.byId.get(id) || null;
    }

    async getWorld() {
        if (!this.world) {
            this.world = this.fetchJSON("world.json")
                .catch(error => {
                    this.world = null;
                    throw error;
                });
        }

        return this.world;
    }

    async getBatch(filename) {
        if (this.batches.has(filename)) {
            const request = this.batches.get(filename);

            // Refresh least-recently-used position.
            this.batches.delete(filename);
            this.batches.set(filename, request);

            return request;
        }

        const request = this.fetchJSON(filename)
            .catch(error => {
                if (this.batches.get(filename) === request) {
                    this.batches.delete(filename);
                }

                throw error;
            });

        this.batches.set(filename, request);

        while (this.batches.size > this.maxBatches) {
            const oldest = this.batches.keys().next().value;
            this.batches.delete(oldest);
        }

        return request;
    }

    async getRecord(id) {
        const entry = this.get(id);

        if (!entry) {
            throw new Error(`Unknown manuscript: ${id}`);
        }

        const batch = await this.getBatch(entry.record_file);
        const record = batch.find(r => r.id === id);

        if (!record) {
            throw new Error(`Missing manuscript record: ${id}`);
        }

        return record;
    }

    members(field, label) {
        const ids = this.collections.get(`${field}:${label}`);

        return ids
            ? [...ids].map(id => this.get(id))
            : [];
    }

    search(query = "", filters = {}) {
        const tokens = normalize(query)
            .split(" ")
            .filter(Boolean);

        return this.index.filter(entry => {
            const haystack = normalize([
                entry.title,
                entry.date,
                ...(entry.programmes || []),
                ...(entry.structural_concepts || []),
                ...(entry.domains || [])
            ].join(" "));

            if (!tokens.every(t => haystack.includes(t))) {
                return false;
            }

            for (const field of [
                "programmes",
                "structural_concepts",
                "domains"
            ]) {
                const selected = filters[field];

                if (selected &&
                    !(entry[field] || []).includes(selected)) {
                    return false;
                }
            }

            if (filters.year &&
                String(entry.date || "Unknown").slice(0, 4)
                    !== filters.year) {
                return false;
            }

            if (typeof filters.classified === "boolean" &&
                Boolean(entry.classified) !== filters.classified) {
                return false;
            }

            return true;
        });
    }

    related(id, limit = 12) {
        const entry = this.get(id);
        if (!entry) return [];

        const scores = new Map();

        const fields = {
            programmes: 3,
            structural_concepts: 2,
            domains: 1
        };

        for (const [field, weight] of Object.entries(fields)) {
            for (const label of entry[field] || []) {
                const members = this.collections.get(
                    `${field}:${label}`
                );

                if (!members) continue;

                // Reduce the influence of ubiquitous labels.
                const contribution = weight * Math.log(
                    1 + this.index.length / members.size
                );

                for (const other of members) {
                    if (other === id) continue;

                    if (!scores.has(other)) {
                        scores.set(other, {
                            id: other,
                            score: 0,
                            evidence: []
                        });
                    }

                    const result = scores.get(other);
                    result.score += contribution;
                    result.evidence.push({field, label});
                }
            }
        }

        return [...scores.values()]
            .sort((a, b) =>
                b.score - a.score ||
                a.id.localeCompare(b.id)
            )
            .slice(0, limit)
            .map(result => ({
                ...result,
                manuscript: this.get(result.id)
            }));
    }
}

export const corpus = new Corpus();
