// The lessons live in the repo's content/ directory. This Zod schema mirrors the Pydantic one in
// apps/api/src/open_english_api/content.py (which the Python tests enforce): keep both in step.
import { defineCollection, z } from "astro:content";
import { glob } from "astro/loaders";

const text = z.string().trim().min(1);

const exercise = z.discriminatedUnion("type", [
  z.object({
    id: z.string(),
    type: z.literal("multiple_choice"),
    prompt: text,
    options: z.array(text).min(2),
    answer: text,
  }),
  z.object({
    id: z.string(),
    type: z.enum(["fill_in", "translate"]),
    prompt: text,
    answer: text,
    accept: z.array(text).default([]),
  }),
]);

const lessons = defineCollection({
  loader: glob({
    pattern: "*/*.md",
    base: "../../content/lessons",
    generateId: ({ data }) => String(data.id),
  }),
  schema: z.object({
    id: z.string().regex(/^[a-z0-9]+(-[a-z0-9]+)*$/),
    title: text,
    level: z.enum(["A1", "A2", "B1", "B2"]),
    order: z.number().int().min(1),
    summary: text,
    objectives: z.array(text).min(1),
    vocabulary: z
      .array(
        z.object({
          term: text,
          translations: z.record(z.string().regex(/^[a-z]{2}$/), text),
          example: text.optional(),
        }),
      )
      .default([]),
    exercises: z.array(exercise).default([]),
    license: z.literal("CC-BY-SA-4.0"),
    authors: z.array(text).min(1),
  }),
});

export const collections = { lessons };
