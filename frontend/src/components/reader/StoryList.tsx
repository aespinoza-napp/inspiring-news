"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import type { Edition } from "@/lib/edition";
import { readerApi, refused } from "@/lib/reader";
import { ReaderLang, ReaderText, dateIn, languageNameIn, readerText, topicName, withLang } from "@/lib/readerText";
import { StoryCard, StoryFeed, storyPath } from "@/lib/stories";
import styles from "./StoryList.module.css";

const PAGE_SIZE = 4;

/**
 * The newsroom's own published articles, newest first, above the checked
 * news they were written from. Absent while nothing is published: an
 * empty "our articles" box would only say the newsroom has not started.
 *
 * Not tied to the feed's topic and language filters, which describe the
 * checked articles: a story's topic is its own, and it may be in Catalan,
 * which no checked article is.
 *
 * The Devastating edition's stories are listed for an operator only
 * (readerApi), and each links to its draft: their public page does not
 * exist, as it is rendered for anyone.
 */
export function StoryList({ lang, edition }: { lang: ReaderLang; edition: Edition }) {
  const t = readerText(lang);
  const [items, setItems] = useState<StoryCard[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    load(0, t, edition)
      .then((feed) => {
        if (cancelled) return;
        setItems(feed.items);
        setTotal(feed.total);
      })
      .catch((exc) => {
        if (!cancelled) setError(exc instanceof Error ? exc.message : String(exc));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
    // Loaded once: a new page language rewords the section, not its stories.
  }, []);

  async function more() {
    setLoading(true);
    try {
      const feed = await load(items.length, t, edition);
      // By id: a story published meanwhile shifts the pages by one.
      setItems((current) => [...current, ...feed.items.filter((item) => !current.some((seen) => seen.id === item.id))]);
      setTotal(feed.total);
      setError(null);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : String(exc));
    } finally {
      setLoading(false);
    }
  }

  if (items.length === 0) {
    // Nothing published, or still loading: no section. A failure is
    // said quietly - the checked articles below still work.
    return error ? <p className="reader-fine">{t.storiesFailed(error)}</p> : null;
  }

  return (
    <section className={styles.section} aria-labelledby="stories-title">
      <h2 id="stories-title" className={styles.title}>
        {t.newsroomTitle}
      </h2>
      <p className={styles.intro}>{t.newsroomIntro}</p>

      <div className={styles.cards}>
        {items.map((story) => (
          <StoryListCard key={story.id} story={story} lang={lang} t={t} edition={edition} />
        ))}
      </div>

      {error && <p className="reader-fine">{error}</p>}

      {items.length < total && (
        <button type="button" className="reader-pager-button" disabled={loading} onClick={more}>
          {loading ? t.loading : t.showMore(total - items.length)}
        </button>
      )}
    </section>
  );
}

function StoryListCard({
  story,
  lang,
  t,
  edition,
}: {
  story: StoryCard;
  lang: ReaderLang;
  t: ReaderText;
  edition: Edition;
}) {
  const published = dateIn(t, story.publishedAt);
  const lead = story.subtitle || story.description;

  return (
    <article className={`card reader-card ${styles.card}`}>
      <p className="reader-byline">
        {published && <time dateTime={story.publishedAt}>{published}</time>}
        <span>{languageNameIn(t, story.language)}</span>
        {story.topic && <span className="reader-topic">{topicName(t, story.topic)}</span>}
      </p>

      <h3 className="reader-card-headline" lang={story.language}>
        <Link href={edition === "positive" ? withLang(storyPath(story.id), lang) : `/drafts/${story.id}`}>{story.title}</Link>
      </h3>

      {lead && (
        <p className="reader-excerpt" lang={story.language}>
          {lead}
        </p>
      )}

      <p className={styles.disclosure}>{t.disclosureShort(story.disclosure.aiWritten, story.disclosure.humanEdited)}</p>
    </article>
  );
}

async function load(offset: number, t: ReaderText, edition: Edition): Promise<StoryFeed> {
  const search = new URLSearchParams({ offset: String(offset), limit: String(PAGE_SIZE) });
  const response = await fetch(readerApi(`stories?${search}`, edition), { cache: "no-store" });
  // The articles below say why; saying it twice is noise.
  if (refused(response, edition)) return { total: 0, offset, limit: PAGE_SIZE, items: [], topics: [], languages: [], published: 0 };
  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(
      typeof data?.detail === "string" ? data.detail : data?.error ?? t.storiesLoadFailed(response.status)
    );
  }

  return data as StoryFeed;
}
