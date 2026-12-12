-- Base migration for Marketly El Posts
-- Creates the private schema (restricted from public/anon/authenticated), enables pgTAP, and adds shared updated_at trigger helper.

create extension if not exists pgtap with schema extensions;

create schema if not exists private;

revoke all on schema private from public;
revoke all on schema private from anon;
revoke all on schema private from authenticated;

create or replace function public.set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at = timezone('utc', now());
  return new;
end;
$$;
