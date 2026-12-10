// Runs the universe's in-browser search and For you (src/scripts/offline.ts)
// under Node, for backend/tests/services/news_map/test_offline.py: reads
// {doc, queries, profiles, today} as JSON on stdin and writes the answers.
// Node strips the types itself (22.6+ with --experimental-strip-types).
import { forYou, search, type ForYouRequest, type OfflineDocument } from "../src/scripts/offline.ts";

const chunks: Buffer[] = [];
for await (const chunk of process.stdin) chunks.push(chunk as Buffer);
const input = JSON.parse(Buffer.concat(chunks).toString("utf-8")) as {
  doc: OfflineDocument;
  queries: string[];
  profiles: ForYouRequest[];
  today: string;
};

process.stdout.write(
  JSON.stringify({
    search: input.queries.map((query) => search(input.doc, query)),
    forYou: input.profiles.map((profile) => forYou(input.doc, profile, input.today)),
  }),
);
