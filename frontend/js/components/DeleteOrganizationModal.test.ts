import { afterEach, describe, expect, test } from 'vitest';
import { mount, type VueWrapper } from '@vue/test-utils';
import { nextTick } from 'vue';
import DeleteOrganizationModal from './DeleteOrganizationModal.vue';

describe('DeleteOrganizationModal', () => {
  let wrapper: VueWrapper | undefined;

  afterEach(() => {
    wrapper?.unmount();
    document.body.innerHTML = '';
  });

  async function open(props: { hasSubscription?: boolean } = {}) {
    wrapper = mount(DeleteOrganizationModal, {
      props: { open: true, orgName: 'Dunder Mifflin', orgSlug: 'dunder-mifflin', hasSubscription: false, ...props },
      attachTo: document.body,
    });
    await nextTick();
  }

  function deleteButton(): HTMLButtonElement {
    const button = [...document.body.querySelectorAll('button')].find((b) =>
      b.textContent?.includes('Delete This Organization'),
    );
    if (!button) throw new Error('The modal has no delete button');
    return button;
  }

  async function type(text: string) {
    const input = document.body.querySelector('input');
    if (!input) throw new Error('The modal has no input');
    input.value = text;
    input.dispatchEvent(new Event('input'));
    await nextTick();
  }

  test('says there is no undo and what goes with the organization', async () => {
    await open();

    const text = document.body.textContent ?? '';
    expect(text).toContain("This can't be undone");
    expect(text).toContain('permanently deleted');
    expect(text).toContain('removed and emailed');
    expect(text).not.toContain('subscription');
  });

  test('mentions the subscription only when there is one', async () => {
    await open({ hasSubscription: true });

    expect(document.body.textContent).toContain('Its subscription will be canceled.');
  });

  test('keeps the delete button disabled until the exact phrase is typed', async () => {
    await open();
    expect(deleteButton().disabled).toBe(true);

    await type('dunder-mifflin');
    expect(deleteButton().disabled).toBe(true);

    await type('delete dunder-mifflin and all its data');
    expect(deleteButton().disabled).toBe(false);
  });
});
