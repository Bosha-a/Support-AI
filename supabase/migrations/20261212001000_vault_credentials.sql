-- Vault-backed credential storage functions and delete trigger in private schema.

grant usage on schema private to service_role;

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
           status = 'unverified',
           last_verified_at = null,
           last_error_code = null
     where user_id = p_user_id
       and provider = p_provider;

    return v_secret_id;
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
    status,
    last_verified_at,
    last_error_code
  )
  values (
    p_user_id,
    p_provider,
    v_secret_id,
    p_key_hint,
    'unverified',
    null,
    null
  );

  return v_secret_id;
end;
$$;

revoke all on function private.store_provider_key(uuid, text, text, text)
  from public, anon, authenticated;
grant execute on function private.store_provider_key(uuid, text, text, text)
  to service_role;

create or replace function private.read_provider_key(
  p_user_id uuid,
  p_provider text
)
returns text
language plpgsql
security definer
set search_path = ''
as $$
declare
  v_secret text;
begin
  if p_provider not in ('gemini', 'openai') then
    raise exception 'Invalid provider: %', p_provider using errcode = '22023';
  end if;

  select ds.decrypted_secret
    into v_secret
    from public.provider_credentials as pc
    join vault.decrypted_secrets as ds
      on ds.id = pc.vault_secret_id
   where pc.user_id = p_user_id
     and pc.provider = p_provider;

  return v_secret;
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
  p_status text,
  p_error_code text,
  p_verified boolean
)
returns void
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

  update public.provider_credentials
     set status = p_status,
         last_error_code = p_error_code,
         last_verified_at = case
           when p_verified then pg_catalog.now()
           else last_verified_at
         end
   where user_id = p_user_id
     and provider = p_provider;
end;
$$;

revoke all on function private.set_credential_status(uuid, text, text, text, boolean)
  from public, anon, authenticated;
grant execute on function private.set_credential_status(uuid, text, text, text, boolean)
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
