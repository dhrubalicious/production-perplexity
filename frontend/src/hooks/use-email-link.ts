import { useLocation } from "react-router";

export function useEmailLink() {
  const { hash } = useLocation();
  return new URLSearchParams(hash.slice(1)).get("token") ?? "";
}
