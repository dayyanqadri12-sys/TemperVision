-- Baseline migration for the users table that was originally created by Alembic.
-- This file is marked as applied on the existing Supabase project so future
-- `supabase db push` commands do not attempt to recreate the table.

create table public.users (
    id serial not null,
    full_name varchar(120) not null,
    email varchar(255) not null,
    role varchar(80) not null,
    hashed_password varchar(255) not null,
    created_at timestamptz not null,
    constraint users_pkey primary key (id),
    constraint uq_users_email unique (email)
);

create index ix_users_email on public.users using btree (email);

alter table public.users enable row level security;
