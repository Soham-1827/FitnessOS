"use client";

import dynamic from "next/dynamic";

/** Fetched when something is about to be deleted, not on every visit. */
export const ConfirmDialog = dynamic(() => import("./ConfirmDialog").then((module) => module.ConfirmDialog));
