-- Vault-backed credential storage functions and delete trigger in private schema.

grant usage on schema private to service_role;

-- A new random revision per saved key. Verification results and job invalidation are
-- written only for the revision they checked, so a slow check of an older key can't
-- overwrite a replacement's status. vault_secret_id can't serve: replace keeps it, and a
-- counter would repeat after delete-and-recreate.
alter table public.provider_credentials
  add column key_revision uuid not null default gen_random_uuid();

create or replace function private.store_provider_key(
  p_user_id uuid,
  p_provider text,
  p_key text,
  p_key_hint text
)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_secret_id uuid;
  v_revision uuid := pg_catalog.gen_random_uuid();
begin
  if p_provider not in ('gemini', 'openai') then
    raise exception 'Invalid provider: %', p_provider using errcode = '22023';
  end if;

  perform pg_catalog.pg_advisory_xact_lock(
    pg_catalog.hashtextextended(
      'provider_key:' || p_user_id::text || ':' || p_provider,
      0
    )
  );

  select pc.vault_secret_id
    into v_secret_id
    from public.provider_credentials as pc
   where pc.user_id = p_user_id
     and pc.provider = p_provider;

  if v_secret_id is not null then
    perform vault.update_secret(v_secret_id, p_key);

    update public.provider_credentials
       set key_hint = p_key_hint,
           key_revision = v_revision,
           status = 'unverified',
           last_verified_at = null,
           last_error_code = null
     where user_id = p_user_id
       and provider = p_provider;

    return v_revision;
  end if;

  v_secret_id := vault.create_secret(
    p_key,
    'provider_key:' || p_user_id::text || ':' || p_provider,
    'BYOK key'
  );

  insert into public.provider_credentials (
    user_id,
    provider,
    vault_secret_id,
    key_hint,
    key_revision,
    status,
    last_verified_at,
    last_error_code
  )
  values (
    p_user_id,
    p_provider,
    v_secret_id,
    p_key_hint,
    v_revision,
    'unverified',
    null,
    null
  );

  return v_revision;
end;
$$;

comment on function private.store_provider_key(uuid, text, text, text) is
  'Creates or replaces the key; returns the new key_revision.';

revoke all on function private.store_provider_key(uuid, text, text, text)
  from public, anon, authenticated;
grant execute on function private.store_provider_key(uuid, text, text, text)
  to service_role;

create or replace function private.read_provider_key(
  p_user_id uuid,
  p_provider text
)
returns table (
  api_key text,
  key_revision uuid,
  key_hint text,
  status text
)
language plpgsql
security definer
set search_path = ''
as $$
begin
  if p_provider not in ('gemini', 'openai') then
    raise exception 'Invalid provider: %', p_provider using errcode = '22023';
  end if;

  -- Key, revision and status come from one snapshot, so a caller can't check one
  -- key's status and then receive a replacement's key.
  return query
  select ds.decrypted_secret,
         pc.key_revision,
         pc.key_hint,
         pc.status
    from public.provider_credentials as pc
    join vault.decrypted_secrets as ds
      on ds.id = pc.vault_secret_id
   where pc.user_id = p_user_id
     and pc.provider = p_provider;
end;
$$;

revoke all on function private.read_provider_key(uuid, text)
  from public, anon, authenticated;
grant execute on function private.read_provider_key(uuid, text)
  to service_role;

create or replace function private.delete_provider_key(
  p_user_id uuid,
  p_provider text
)
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
begin
  if p_provider not in ('gemini', 'openai') then
    raise exception 'Invalid provider: %', p_provider using errcode = '22023';
  end if;

  delete from public.provider_credentials
   where user_id = p_user_id
     and provider = p_provider;

  return found;
end;
$$;

revoke all on function private.delete_provider_key(uuid, text)
  from public, anon, authenticated;
grant execute on function private.delete_provider_key(uuid, text)
  to service_role;

create or replace function private.set_credential_status(
  p_user_id uuid,
  p_provider text,
  p_revision uuid,
  p_status text,
  p_error_code text,
  p_verified boolean
)
returns table (
  provider text,
  key_hint text,
  status text,
  last_verified_at timestamptz,
  last_error_code text
)
language plpgsql
security definer
set search_path = ''
as $$
begin
  if p_provider not in ('gemini', 'openai') then
    raise exception 'Invalid provider: %', p_provider using errcode = '22023';
  end if;

  if p_status not in ('unverified', 'valid', 'invalid') then
    raise exception 'Invalid status: %', p_status using errcode = '22023';
  end if;

  if p_revision is null then
    raise exception 'p_revision is required' using errcode = '22023';
  end if;

  -- Only the revision that was checked; returns no row when it was replaced or removed.
  return query
  update public.provider_credentials as pc
     set status = p_status,
         last_error_code = p_error_code,
         last_verified_at = case
           when p_verified then pg_catalog.now()
           else pc.last_verified_at
         end
   where pc.user_id = p_user_id
     and pc.provider = p_provider
     and pc.key_revision = p_revision
  returning pc.provider, pc.key_hint, pc.status, pc.last_verified_at, pc.last_error_code;
end;
$$;

revoke all on function private.set_credential_status(uuid, text, uuid, text, text, boolean)
  from public, anon, authenticated;
grant execute on function private.set_credential_status(uuid, text, uuid, text, text, boolean)
  to service_role;

create or replace function private.list_credentials(p_user_id uuid)
returns table (
  provider text,
  key_hint text,
  status text,
  last_verified_at timestamptz,
  last_error_code text
)
language plpgsql
security definer
set search_path = ''
as $$
begin
  return query
  select pc.provider,
         pc.key_hint,
         pc.status,
         pc.last_verified_at,
         pc.last_error_code
    from public.provider_credentials as pc
   where pc.user_id = p_user_id
   order by pc.provider;
end;
$$;

revoke all on function private.list_credentials(uuid)
  from public, anon, authenticated;
grant execute on function private.list_credentials(uuid)
  to service_role;

create or replace function private.on_credential_deleted()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  delete from vault.secrets
   where id = old.vault_secret_id;

  return old;
end;
$$;

revoke all on function private.on_credential_deleted()
  from public, anon, authenticated;

create trigger on_provider_credential_deleted
  after delete on public.provider_credentials
  for each row execute function private.on_credential_deleted();
