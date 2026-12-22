<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue';
import { RouterLink } from 'vue-router';
import ThemeToggle from '@/components/ThemeToggle.vue';
import AppNotificationBell from '@/components/AppNotificationBell.vue';
import TimezoneDetectModal from '@/components/TimezoneDetectModal.vue';
import ImpersonationBanner from '@/components/ImpersonationBanner.vue';
import UserAvatar from '@/components/UserAvatar.vue';
import TrialEndingBanner from '@/components/billing/TrialEndingBanner.vue';
import PastDueBanner from '@/components/billing/PastDueBanner.vue';
import { useNotifications } from '@/composables/useNotifications';
import { useAppStore } from '@/stores/app';
import { orgSettingsTabs } from '@/utils/orgSettings';
import { stopImpersonating } from '@/utils/hijack';
import { isDebugToolbarOn, toggleDebugToolbar } from '@/utils/debugToolbar';
import {
  ArrowLeftRight,
  Bug,
  ChevronDown,
  CirclePlus,
  CircleUser,
  CircleX,
  Database,
  Inbox,
  LogOut,
  Mail,
  Menu,
  Settings,
  Users,
  Wrench,
  X,
} from 'lucide-vue-next';

const appStore = useAppStore();
// The org menu's Settings link opens the first settings tab the user's role lets them open.
const firstSettingsTab = computed(() => orgSettingsTabs(appStore)[0]);
const { startPolling, stopPolling } = useNotifications();
const orgDropdownOpen = ref(false);
const userDropdownOpen = ref(false);
const mobileMenuOpen = ref(false);

// The superuser's links to this stack's Mailpit and Silo consoles, whose ports differ in each git worktree.
const devToolUrls = computed(() => {
  const ports = appStore.devToolPorts;
  if (!ports) return null;
  const host = window.location.hostname || 'localhost';
  return { mailpit: `http://${host}:${ports.mailpit}/`, silo: `http://${host}:${ports.silo_console}/` };
});
const debugToolbarOn = isDebugToolbarOn();

function closeAllDropdowns() {
  orgDropdownOpen.value = false;
  userDropdownOpen.value = false;
  mobileMenuOpen.value = false;
}

function toggleOrgDropdown() {
  userDropdownOpen.value = false;
  orgDropdownOpen.value = !orgDropdownOpen.value;
}

function toggleUserDropdown() {
  orgDropdownOpen.value = false;
  userDropdownOpen.value = !userDropdownOpen.value;
}

function toggleMobileMenu() {
  orgDropdownOpen.value = false;
  userDropdownOpen.value = false;
  mobileMenuOpen.value = !mobileMenuOpen.value;
}

function handleClickOutside(e: MouseEvent) {
  if (!(e.target instanceof Element && e.target.closest('[data-dropdown="nav"]'))) {
    closeAllDropdowns();
  }
}

onMounted(() => {
  document.addEventListener('click', handleClickOutside);
  startPolling();
});

onUnmounted(() => {
  document.removeEventListener('click', handleClickOutside);
  stopPolling();
});
</script>

<template>
  <ImpersonationBanner />
  <PastDueBanner />
  <TrialEndingBanner />
  <nav class="border-b border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900">
    <div class="mx-auto w-full px-4 sm:px-6 lg:px-8">
      <div class="flex h-14 items-center justify-between">
        <div class="flex items-center gap-6">
          <RouterLink class="text-lg font-semibold text-gray-900 dark:text-white" to="/">
            {{ appStore.siteName }}
          </RouterLink>
        </div>
        <div class="flex items-center gap-1">
          <AppNotificationBell />
          <!-- Desktop controls -->
          <div class="hidden lg:flex items-center gap-1">
            <!-- Org dropdown -->
            <template v-if="appStore.isOrg && appStore.org">
              <div class="relative" data-dropdown="nav">
                <button
                  class="cursor-pointer flex items-center gap-1.5 px-2 py-1.5 text-sm font-medium text-gray-700 hover:text-gray-900 dark:text-gray-300 dark:hover:text-white"
                  @click.stop="toggleOrgDropdown"
                >
                  {{ appStore.org.name }}
                  <ChevronDown class="h-4 w-4 text-gray-400" aria-hidden="true" />
                </button>
                <div
                  v-show="orgDropdownOpen"
                  class="absolute right-0 top-full z-50 mt-1 w-56 rounded-md border border-gray-200 bg-white py-1 shadow-lg dark:bg-gray-800 dark:border-gray-700"
                >
                  <RouterLink
                    v-if="firstSettingsTab"
                    class="cursor-pointer flex items-center gap-2 px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
                    :to="{ name: firstSettingsTab.name, params: { slug: appStore.org.slug } }"
                    @click="closeAllDropdowns"
                  >
                    <Settings class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
                    Settings
                  </RouterLink>
                  <div v-if="firstSettingsTab" class="my-1 border-t border-gray-100 dark:border-gray-700" />
                  <RouterLink
                    v-if="appStore.orgMemberCount > 0"
                    class="cursor-pointer flex items-center gap-2 px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
                    :to="{ name: 'org-switch' }"
                    @click="closeAllDropdowns"
                  >
                    <ArrowLeftRight class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
                    Switch Organization
                  </RouterLink>
                  <RouterLink
                    class="cursor-pointer flex items-center gap-2 px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
                    :to="{ name: 'org-create' }"
                    @click="closeAllDropdowns"
                  >
                    <CirclePlus class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
                    Create Organization
                  </RouterLink>
                </div>
              </div>
            </template>
            <template v-else-if="appStore.orgMemberCount > 0">
              <RouterLink
                class="cursor-pointer flex items-center gap-1.5 rounded-md border border-dashed border-gray-300 px-3 py-1.5 text-sm text-gray-500 hover:border-gray-400 hover:bg-gray-50 hover:text-gray-700 dark:border-gray-600 dark:text-gray-400 dark:hover:border-gray-500 dark:hover:bg-gray-800 dark:hover:text-gray-300"
                :to="{ name: 'org-switch' }"
              >
                <ArrowLeftRight class="h-4 w-4" aria-hidden="true" />
                Switch Organization
              </RouterLink>
            </template>
            <template v-else>
              <RouterLink
                class="cursor-pointer flex items-center gap-1.5 rounded-md border border-dashed border-gray-300 px-3 py-1.5 text-sm text-gray-500 hover:border-gray-400 hover:bg-gray-50 hover:text-gray-700 dark:border-gray-600 dark:text-gray-400 dark:hover:border-gray-500 dark:hover:bg-gray-800 dark:hover:text-gray-300"
                :to="{ name: 'org-create' }"
              >
                <CirclePlus class="h-4 w-4" aria-hidden="true" />
                Create Organization
              </RouterLink>
            </template>

            <span aria-hidden="true" class="mx-2 h-6 w-px bg-gray-200 dark:bg-gray-700" />

            <!-- User dropdown -->
            <div class="relative" data-dropdown="nav">
              <button
                class="flex cursor-pointer items-center p-1.5"
                aria-label="User Menu"
                @click.stop="toggleUserDropdown"
              >
                <UserAvatar
                  v-if="appStore.user"
                  :src="appStore.user.avatar_url || ''"
                  :name="
                    `${appStore.user.first_name || ''} ${appStore.user.last_name || ''}`.trim() ||
                    appStore.user.email ||
                    ''
                  "
                  class="!h-8 !w-8 !text-xs transition hover:opacity-80 hover:ring-2 hover:ring-gray-300 dark:hover:ring-gray-600"
                />
              </button>
              <div
                v-show="userDropdownOpen"
                class="absolute right-0 top-full z-50 mt-1 w-56 rounded-md border border-gray-200 bg-white py-1 shadow-lg dark:bg-gray-800 dark:border-gray-700"
              >
                <RouterLink
                  class="cursor-pointer flex items-center gap-2 px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
                  :to="{ name: 'account-general' }"
                  @click="closeAllDropdowns"
                >
                  <CircleUser class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
                  Account Settings
                </RouterLink>
                <ThemeToggle />
                <div class="my-1 border-t border-gray-100 dark:border-gray-700" />
                <RouterLink
                  class="cursor-pointer flex items-center gap-2 px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
                  :to="{ name: 'logout' }"
                  @click="closeAllDropdowns"
                >
                  <LogOut class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
                  Sign Out
                </RouterLink>
                <template
                  v-if="
                    appStore.user && (appStore.user.is_staff || appStore.user.is_hijacked || appStore.user.is_superuser)
                  "
                >
                  <div class="my-1 border-t border-gray-100 dark:border-gray-700" />
                  <a
                    v-if="appStore.user.is_staff"
                    class="cursor-pointer flex items-center gap-2 px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
                    href="/admin/"
                  >
                    <Wrench class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
                    Django Admin
                  </a>
                  <button
                    v-if="appStore.user.is_hijacked"
                    type="button"
                    class="w-full text-left cursor-pointer flex items-center gap-2 px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
                    @click="stopImpersonating"
                  >
                    <CircleX class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
                    Stop Impersonating
                  </button>
                  <RouterLink
                    v-if="appStore.user.is_superuser && !appStore.user.is_hijacked"
                    class="cursor-pointer flex items-center gap-2 px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
                    :to="{ name: 'impersonate' }"
                    @click="closeAllDropdowns"
                  >
                    <Users class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
                    Impersonate User
                  </RouterLink>
                  <RouterLink
                    v-if="appStore.user.is_superuser && !appStore.user.is_hijacked"
                    class="cursor-pointer flex items-center gap-2 px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
                    :to="{ name: 'test-notifications' }"
                    @click="closeAllDropdowns"
                  >
                    <Mail class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
                    Test Notifications
                  </RouterLink>
                  <template v-if="appStore.user.is_superuser && appStore.instance !== 'prod' && devToolUrls">
                    <a
                      class="cursor-pointer flex items-center gap-2 px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
                      :href="devToolUrls.mailpit"
                      target="_blank"
                      rel="noopener"
                    >
                      <Inbox class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
                      Mailpit
                    </a>
                    <a
                      class="cursor-pointer flex items-center gap-2 px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
                      :href="devToolUrls.silo"
                      target="_blank"
                      rel="noopener"
                    >
                      <Database class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
                      Silo Admin
                    </a>
                  </template>
                </template>
                <template v-if="appStore.debug">
                  <div class="my-1 border-t border-gray-100 dark:border-gray-700" />
                  <button
                    type="button"
                    class="w-full text-left cursor-pointer flex items-center gap-2 px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
                    @click="toggleDebugToolbar"
                  >
                    <Bug class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
                    Debug Toolbar
                    <span class="ml-auto text-xs text-gray-400 dark:text-gray-500">{{
                      debugToolbarOn ? 'On' : 'Off'
                    }}</span>
                  </button>
                </template>
              </div>
            </div>
          </div>

          <!-- Mobile hamburger -->
          <div class="lg:hidden" data-dropdown="nav">
            <button
              class="cursor-pointer rounded-md p-1.5 text-gray-500 hover:bg-gray-100 dark:text-gray-400 dark:hover:bg-gray-800"
              :aria-label="mobileMenuOpen ? 'Close Menu' : 'Open Menu'"
              :aria-expanded="mobileMenuOpen"
              @click.stop="toggleMobileMenu"
            >
              <Menu v-if="!mobileMenuOpen" class="h-6 w-6" aria-hidden="true" />
              <X v-else class="h-6 w-6" aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>

      <!-- Mobile menu -->
      <div
        v-if="mobileMenuOpen"
        class="lg:hidden border-t border-gray-200 py-2 dark:border-gray-700"
        data-dropdown="nav"
      >
        <!-- Identity -->
        <div v-if="appStore.user" class="flex items-center gap-3 px-4 py-3">
          <UserAvatar
            :src="appStore.user.avatar_url || ''"
            :name="
              `${appStore.user.first_name || ''} ${appStore.user.last_name || ''}`.trim() || appStore.user.email || ''
            "
            class="!h-9 !w-9 !text-sm"
          />
          <div class="min-w-0 flex-1">
            <div class="truncate text-sm font-medium text-gray-900 dark:text-white">
              {{ `${appStore.user.first_name || ''} ${appStore.user.last_name || ''}`.trim() || appStore.user.email }}
            </div>
            <div
              v-if="(appStore.user.first_name || appStore.user.last_name) && appStore.user.email"
              class="truncate text-xs text-gray-500 dark:text-gray-400"
            >
              {{ appStore.user.email }}
            </div>
          </div>
        </div>

        <div class="my-1 border-t border-gray-100 dark:border-gray-700" />

        <!-- Org section -->
        <template v-if="appStore.isOrg && appStore.org">
          <div class="px-4 pt-2 pb-1 text-xs font-semibold uppercase tracking-wide text-gray-500 dark:text-gray-400">
            {{ appStore.org.name }}
          </div>
          <RouterLink
            v-if="firstSettingsTab"
            class="cursor-pointer flex items-center gap-2 rounded px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
            :to="{ name: firstSettingsTab.name, params: { slug: appStore.org.slug } }"
            @click="closeAllDropdowns"
          >
            <Settings class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
            Settings
          </RouterLink>
          <RouterLink
            v-if="appStore.orgMemberCount > 0"
            class="cursor-pointer flex items-center gap-2 rounded px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
            :to="{ name: 'org-switch' }"
            @click="closeAllDropdowns"
          >
            <ArrowLeftRight class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
            Switch Organization
          </RouterLink>
          <RouterLink
            class="cursor-pointer flex items-center gap-2 rounded px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
            :to="{ name: 'org-create' }"
            @click="closeAllDropdowns"
          >
            <CirclePlus class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
            Create Organization
          </RouterLink>
        </template>
        <template v-else-if="appStore.orgMemberCount > 0">
          <RouterLink
            class="cursor-pointer flex items-center gap-2 rounded px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
            :to="{ name: 'org-switch' }"
            @click="closeAllDropdowns"
          >
            <ArrowLeftRight class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
            Switch Organization
          </RouterLink>
        </template>
        <template v-else>
          <RouterLink
            class="cursor-pointer flex items-center gap-2 rounded px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
            :to="{ name: 'org-create' }"
            @click="closeAllDropdowns"
          >
            <CirclePlus class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
            Create Organization
          </RouterLink>
        </template>

        <div class="my-1 border-t border-gray-100 dark:border-gray-700" />

        <!-- Account section -->
        <RouterLink
          class="cursor-pointer flex items-center gap-2 rounded px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
          :to="{ name: 'account-general' }"
          @click="closeAllDropdowns"
        >
          <CircleUser class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
          Account Settings
        </RouterLink>
        <ThemeToggle />
        <RouterLink
          class="cursor-pointer flex items-center gap-2 rounded px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
          :to="{ name: 'logout' }"
          @click="closeAllDropdowns"
        >
          <LogOut class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
          Sign Out
        </RouterLink>

        <!-- Admin section -->
        <template
          v-if="appStore.user && (appStore.user.is_staff || appStore.user.is_hijacked || appStore.user.is_superuser)"
        >
          <div class="my-1 border-t border-gray-100 dark:border-gray-700" />
          <a
            v-if="appStore.user.is_staff"
            class="cursor-pointer flex items-center gap-2 rounded px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
            href="/admin/"
          >
            <Wrench class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
            Django Admin
          </a>
          <button
            v-if="appStore.user.is_hijacked"
            type="button"
            class="w-full text-left cursor-pointer flex items-center gap-2 rounded px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
            @click="stopImpersonating"
          >
            <CircleX class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
            Stop Impersonating
          </button>
          <RouterLink
            v-if="appStore.user.is_superuser && !appStore.user.is_hijacked"
            class="cursor-pointer flex items-center gap-2 rounded px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
            :to="{ name: 'impersonate' }"
            @click="closeAllDropdowns"
          >
            <Users class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
            Impersonate User
          </RouterLink>
          <RouterLink
            v-if="appStore.user.is_superuser && !appStore.user.is_hijacked"
            class="cursor-pointer flex items-center gap-2 rounded px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
            :to="{ name: 'test-notifications' }"
            @click="closeAllDropdowns"
          >
            <Mail class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
            Test Notifications
          </RouterLink>
          <template v-if="appStore.user.is_superuser && appStore.instance !== 'prod' && devToolUrls">
            <a
              class="cursor-pointer flex items-center gap-2 rounded px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
              :href="devToolUrls.mailpit"
              target="_blank"
              rel="noopener"
            >
              <Inbox class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
              Mailpit
            </a>
            <a
              class="cursor-pointer flex items-center gap-2 rounded px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
              :href="devToolUrls.silo"
              target="_blank"
              rel="noopener"
            >
              <Database class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
              Silo Admin
            </a>
          </template>
        </template>

        <!-- Dev tools -->
        <template v-if="appStore.debug">
          <div class="my-1 border-t border-gray-100 dark:border-gray-700" />
          <button
            type="button"
            class="w-full text-left cursor-pointer flex items-center gap-2 rounded px-4 py-2 text-sm text-gray-700 hover:bg-gray-100 dark:text-gray-300 dark:hover:bg-gray-700"
            @click="toggleDebugToolbar"
          >
            <Bug class="h-4 w-4 text-gray-400 dark:text-gray-500" aria-hidden="true" />
            Debug Toolbar
            <span class="ml-auto text-xs text-gray-400 dark:text-gray-500">{{ debugToolbarOn ? 'On' : 'Off' }}</span>
          </button>
        </template>
      </div>
    </div>
  </nav>

  <main class="mx-auto w-full max-w-7xl px-4 sm:px-6 lg:px-8 mt-6 pb-8 flex-1">
    <slot />
  </main>

  <TimezoneDetectModal />
</template>
