-- Run this once in the existing Neon PostgreSQL database.
-- Stores user-owned conversations separately from the public RAG documents table.

CREATE TABLE IF NOT EXISTS public.users (
    firebase_uid text PRIMARY KEY,
    email text NOT NULL,
    display_name text,
    photo_url text,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.conversations (
    id uuid PRIMARY KEY,
    firebase_uid text NOT NULL REFERENCES public.users(firebase_uid) ON DELETE CASCADE,
    title text NOT NULL DEFAULT 'محادثة جديدة',
    regulation_version text NOT NULL DEFAULT '2023'
        CHECK (regulation_version IN ('2019', '2023', 'official')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS conversations_user_updated_idx
    ON public.conversations (firebase_uid, updated_at DESC);

CREATE TABLE IF NOT EXISTS public.conversation_messages (
    id bigserial PRIMARY KEY,
    conversation_id uuid NOT NULL REFERENCES public.conversations(id) ON DELETE CASCADE,
    firebase_uid text NOT NULL REFERENCES public.users(firebase_uid) ON DELETE CASCADE,
    role text NOT NULL CHECK (role IN ('user', 'assistant')),
    content text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS conversation_messages_owner_idx
    ON public.conversation_messages (firebase_uid, conversation_id, id);
