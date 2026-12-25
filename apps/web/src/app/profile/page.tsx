"use client";

import * as React from "react";
import { RouteGuard } from "@/components/auth/route-guard";
import { WorkspaceShell } from "@/components/workspace/workspace-shell";
import { AppSidebar } from "@/components/workspace/app-sidebar";
import { StudentProfileView } from "@/components/profile/student-profile-view";
import { LecturerProfileView } from "@/components/profile/lecturer-profile-view";
import { StakeholderProfileView } from "@/components/profile/stakeholder-profile-view";
import { useAppState } from "@/components/providers/app-providers";
import { Badge } from "@/components/ui/badge";

function ProfileWorkspace() {
  const { currentUser, studentProfile, lecturerProfile, stakeholderProfile } =
    useAppState();
  const isLecturer = currentUser.role === "lecturer";
  const isStakeholder = currentUser.role === "stakeholder";

  const headerTitle = isLecturer
    ? "Profil & Pembimbingan Dosen"
    : isStakeholder
      ? "Profil Stakeholder"
      : "Profil & Privasi Mahasiswa";

  const statusBadge = isLecturer ? (
    <Badge variant={lecturerProfile.open_to_supervision ? "brand" : "neutral"}>
      <span
        className={`size-1.5 rounded-full ${
          lecturerProfile.open_to_supervision ? "bg-brand" : "bg-ink-subtle"
        }`}
      />
      <span>
        {lecturerProfile.open_to_supervision ? "Tersedia Membimbing" : "Nonaktif"}
      </span>
    </Badge>
  ) : isStakeholder ? (
    <Badge variant="brand">
      {stakeholderProfile.account_type === "company"
        ? "Perusahaan • Terverifikasi"
        : "Individu • Terverifikasi"}
    </Badge>
  ) : (
    <Badge variant={studentProfile.open_to_discovery ? "brand" : "neutral"}>
      {studentProfile.open_to_discovery ? "Public" : "Private"}
    </Badge>
  );

  return (
    <WorkspaceShell
      sidebarTitle="Menu Navigasi Profil"
      headerTitle={headerTitle}
      headerActions={<div className="hidden sm:flex">{statusBadge}</div>}
      sidebar={({ collapsed, onToggleCollapse, onNavigate }) => (
        <AppSidebar
          collapsed={collapsed}
          onToggleCollapse={onToggleCollapse}
          onNavigate={onNavigate}
        />
      )}
    >
      <main className="min-h-0 flex-1 overflow-y-auto pb-8">
        {isLecturer ? (
          <LecturerProfileView />
        ) : isStakeholder ? (
          <StakeholderProfileView />
        ) : (
          <StudentProfileView />
        )}
      </main>
    </WorkspaceShell>
  );
}

export default function ProfilePage() {
  return (
    <RouteGuard allowedRoles={["student", "lecturer", "stakeholder"]}>
      <ProfileWorkspace />
    </RouteGuard>
  );
}
