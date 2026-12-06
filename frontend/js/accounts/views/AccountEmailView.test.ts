import { afterEach, describe, expect, test, vi } from 'vitest';
import { flushPromises, mount } from '@vue/test-utils';
import type { components } from '@/api/allauth';
import { initAppStore } from '@/stores/app';
import { ApiError } from '@/utils/api';
import AccountEmailView from './AccountEmailView.vue';
import { authApi } from '../api';

type EmailAddress = components['schemas']['EmailAddress'];

vi.mock('../api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../api')>();
  return {
    ...actual,
    authApi: {
      ...actual.authApi,
      listEmails: vi.fn(),
      addEmail: vi.fn(),
      setPrimaryEmail: vi.fn(),
      resendVerification: vi.fn(),
      removeEmail: vi.fn(),
    },
  };
});

async function mountWithEmails(emails: EmailAddress[]) {
  initAppStore();
  vi.mocked(authApi.listEmails).mockResolvedValue({ status: 200, data: emails });
  const wrapper = mount(AccountEmailView, {
    global: {
      stubs: {
        AccountLayout: { template: '<div><slot /></div>' },
        ConfirmModal: {
          template: '<div />',
          methods: { confirm: vi.fn().mockResolvedValue(true) },
        },
      },
    },
  });
  await flushPromises();
  return wrapper;
}

function rowFor(wrapper: Awaited<ReturnType<typeof mountWithEmails>>, email: string) {
  const row = wrapper.findAll('li').find((li) => li.text().includes(email));
  if (!row) throw new Error(`No row found for ${email}`);
  return row;
}

function buttonLabels(row: ReturnType<typeof rowFor>) {
  return row.findAll('button').map((btn) => btn.text().trim());
}

describe('AccountEmailView', () => {
  afterEach(() => {
    vi.clearAllMocks();
  });

  test('shows no row actions for a single verified primary email', async () => {
    const wrapper = await mountWithEmails([{ email: 'primary@example.com', primary: true, verified: true }]);
    const row = rowFor(wrapper, 'primary@example.com');

    expect(row.text()).toContain('Primary');
    expect(row.text()).toContain('Verified');
    expect(buttonLabels(row)).toEqual([]);
  });

  test('shows only applicable contextual actions for each email state', async () => {
    const wrapper = await mountWithEmails([
      { email: 'unverified@example.com', primary: false, verified: false },
      { email: 'secondary@example.com', primary: false, verified: true },
      { email: 'primary@example.com', primary: true, verified: true },
    ]);

    // Primary is ordered first, followed by verified, then unverified.
    expect(wrapper.findAll('li').map((li) => li.get('span').text())).toEqual([
      'primary@example.com',
      'secondary@example.com',
      'unverified@example.com',
    ]);

    expect(buttonLabels(rowFor(wrapper, 'primary@example.com'))).toEqual([]);
    expect(buttonLabels(rowFor(wrapper, 'secondary@example.com'))).toEqual(['Make Primary', 'Remove']);
    expect(buttonLabels(rowFor(wrapper, 'unverified@example.com'))).toEqual(['Resend Verification', 'Remove']);
  });

  test('allows making an unverified secondary email primary when no email is verified', async () => {
    const wrapper = await mountWithEmails([
      { email: 'primary@example.com', primary: true, verified: false },
      { email: 'other@example.com', primary: false, verified: false },
    ]);

    expect(buttonLabels(rowFor(wrapper, 'primary@example.com'))).toEqual(['Resend Verification']);
    expect(buttonLabels(rowFor(wrapper, 'other@example.com'))).toEqual([
      'Resend Verification',
      'Make Primary',
      'Remove',
    ]);
  });

  test('calls setPrimaryEmail and resendVerification for the clicked row', async () => {
    vi.mocked(authApi.setPrimaryEmail).mockResolvedValue({ status: 200, data: [] });
    vi.mocked(authApi.resendVerification).mockResolvedValue({ status: 200 });
    const wrapper = await mountWithEmails([
      { email: 'primary@example.com', primary: true, verified: true },
      { email: 'secondary@example.com', primary: false, verified: true },
      { email: 'pending@example.com', primary: false, verified: false },
    ]);

    const makePrimaryBtn = rowFor(wrapper, 'secondary@example.com')
      .findAll('button')
      .find((b) => b.text().trim() === 'Make Primary');
    await makePrimaryBtn?.trigger('click');
    await flushPromises();
    expect(authApi.setPrimaryEmail).toHaveBeenCalledWith('secondary@example.com');

    const resendBtn = rowFor(wrapper, 'pending@example.com')
      .findAll('button')
      .find((b) => b.text().trim() === 'Resend Verification');
    await resendBtn?.trigger('click');
    await flushPromises();
    expect(authApi.resendVerification).toHaveBeenCalledWith('pending@example.com');
  });

  test('labels the add-email input directly and surfaces field errors', async () => {
    vi.mocked(authApi.addEmail).mockRejectedValue(
      new ApiError(new Response(null, { status: 400 }), {
        status: 400,
        errors: [{ param: 'email', message: 'Already in use.' }],
      }),
    );
    const wrapper = await mountWithEmails([{ email: 'primary@example.com', primary: true, verified: true }]);

    const labels = wrapper.findAll('label');
    expect(labels.map((l) => l.text().trim())).toEqual(['Add Email Address']);

    const input = wrapper.get(`#${labels[0].attributes('for')}`);
    await input.setValue('  taken@example.com  ');
    await wrapper.get('form').trigger('submit');
    await flushPromises();

    expect(authApi.addEmail).toHaveBeenCalledWith('taken@example.com');
    expect(input.attributes('aria-invalid')).toBe('true');
    expect(wrapper.get(`#${input.attributes('aria-describedby')}`).text()).toBe('Already in use.');
  });
});
