export interface UserProfileData { first_name?: string; last_name?: string; phone?: string | null; bio?: string | null; birth_date?: string | null; city_id?: number | null; language?: string; }
export interface User { id: number; email: string; first_name?: string; last_name?: string; phone?: string; bio?: string; roles?: string[]; status?: string; profile?: UserProfileData | null; created_at?: string | null; }
export interface ProfileUpdate { first_name?: string; last_name?: string; phone?: string | null; bio?: string | null; birth_date?: string | null; language?: string; }
export interface TokenOut { access_token: string; user: User; }
export interface Page<T> { items: T[]; total: number; page: number; size: number; }
export interface Msg { detail: string; }
export interface Ref { id: number; name: string; region_id?: number; }
export interface Img { id: number; url?: string; path?: string; }
export interface PropertyCard { id: number; title: string; price: number; city_name?: string; images?: Img[]; is_favorite?: boolean; status?: string; coliving?: boolean; rooms?: number | null;surface_m2?: number | null;category_name?: string | null;}
export interface PropertyDetail extends PropertyCard { description?: string; rooms?: number; surface_m2?: number | null; available_from?: string | null; coliving_allowed?: boolean; max_roommates?: number; owner_id?: number; address?: string; conditions?: string;category_name?: string | null; }
export interface PropertyPayload { title: string; description: string; price: number; rooms: number; surface_m2: number | null; city_id: number; category_id: number; address: string; coliving_allowed: boolean; max_roommates: number; conditions: string; available_from: string | null; publish?: boolean; submit_for_review?: boolean; }
export interface PropertyStats { views: number; favorites: number; rental_requests: number; pending_rental_requests?: number; visits?: number; reviews_count?: number; rating_avg?: number | null; status?: string; }
export interface OwnerPropertyStat { id: number; title: string; status: string; price: number; city_name: string; category_name: string; cover?: string | null; views: number; favorites: number; rental_requests: number; pending_rental_requests: number; visits: number; reviews_count: number; rating_avg?: number | null; rejection_reason?: string | null; created_at?: string | null; }
export interface OwnerStatsSummary { total_properties: number; total_views: number; total_favorites: number; total_rental_requests: number; pending_rental_requests: number; total_visits: number; by_status: Record<string, number>; }
export interface OwnerStats { summary: OwnerStatsSummary; items: OwnerPropertyStat[]; }
export interface PropertyFilters { q?: string; city_id?: number | string; category_id?: number | string; min_price?: number | string; max_price?: number | string; min_rooms?: number | string; coliving?: boolean | ''; sort?: string; }
export interface RentalRequest {
  id: number;
  property_id?: number;
  property_title?: string;
  applicant_label?: string;
  applicant_user_id?: number | null;
  status: string;
  message?: string | null;
  desired_move_in?: string | null;
  created_at?: string | null;
  property?: PropertyCard;
  group_id?: number | null;
  property_price?: number | string | null;
  property_city?: string | null;
  property_cover?: string | null;
  payment_id?: number | null;
  payment_status?: string | null;
  ticket_number?: string | null;
}
export interface PaymentPreview {
  rental_request_id: number;
  property_id: number;
  property_title: string;
  property_city: string;
  rent_amount: number | string;
  tenant_fee: number | string;
  total_amount: number | string;
  commission_rate: number | string;
  platform_commission: number | string;
  owner_net_amount: number | string;
  currency: string;
  konnect_simulation_mode: boolean;
}
export interface Payment {
  id: number;
  rental_request_id: number;
  property_id: number;
  property_title: string;
  property_city: string;
  property_address?: string | null;
  payer_id: number;
  payer_name: string;
  payer_email?: string;
  owner_id: number;
  owner_name: string;
  owner_email?: string;
  applicant_label: string;
  is_group: boolean;
  provider: string;
  konnect_payment_ref?: string | null;
  pay_url?: string | null;
  order_id: string;
  currency: string;
  rent_amount: number | string;
  tenant_fee: number | string;
  total_amount: number | string;
  commission_rate: number | string;
  platform_commission: number | string;
  owner_net_amount: number | string;
  status: 'PENDING' | 'PAID' | 'FAILED' | 'CANCELLED' | string;
  payment_method?: string | null;
  ticket_number?: string | null;
  ticket_code?: string | null;
  paid_at?: string | null;
  created_at?: string | null;
}
export interface PaymentInitOut {
  payment: Payment;
  pay_url: string;
  payment_ref: string;
  is_sandbox_simulation: boolean;
}
export interface PaymentTicket {
  ticket_number: string;
  ticket_code: string;
  payment_id: number;
  rental_request_id: number;
  order_id: string;
  konnect_payment_ref?: string | null;
  provider: string;
  payment_method?: string | null;
  status: string;
  paid_at?: string | null;
  currency: string;
  rent_amount: number | string;
  tenant_fee: number | string;
  total_amount: number | string;
  commission_rate: number | string;
  platform_commission: number | string;
  owner_net_amount: number | string;
  property_id: number;
  property_title: string;
  property_city: string;
  property_address?: string | null;
  tenant_name: string;
  tenant_email: string;
  owner_name: string;
  owner_email: string;
  applicant_label: string;
  is_group: boolean;
}
export interface Slot {
  id: number;
  proposed_by_id?: number;
  starts_at: string;
  ends_at: string;
  is_selected?: boolean;
}
export interface Visit {
  id: number;
  status: string;
  property_id?: number;
  property_title?: string;
  requester_id?: number;
  note?: string | null;
  slots?: Slot[];
}
export interface ChatAttachment {
  id: number;
  original_name: string;
  mime_type: string;
  size_bytes: number;
}
export interface ChatMessage {
  id: number;
  conversation_id?: number;
  sender_id: number;
  body: string | null;
  property_id?: number | null;
  created_at?: string | null;
  status?: 'sent' | 'read' | string;
  attachments?: ChatAttachment[];
}
export interface Conversation {
  id: number;
  type?: string;
  title?: string;
  member_ids?: number[];
  last_message?: ChatMessage | null;
  unread_count?: number;
}
export interface AppNotification { id: number; title: string; body?: string; is_read: boolean; }
export interface NotificationList { items: AppNotification[]; unread_count: number; }
export type Schedule = 'EARLY' | 'NIGHT' | 'FLEXIBLE';
export interface RoommateProfile {id?: number; user_id: number; city_id?: number | null;budget_min?: number | string | null; budget_max?: number | string | null;smoker: boolean; has_pets: boolean; schedule: Schedule;cleanliness: number; sociability: number;about?: string | null; is_active: boolean;looking_for?: 'ROOM' | 'HOUSE';}
export interface RoommateMatch { profile: RoommateProfile; display_name: string; score: number; }
export interface RoommateRequest { id: number; status: string; message?: string | null; sender_id?: number; receiver_id?: number; created_at?: string; }
export interface GroupMember { user_id: number; name: string; role: string; }
export interface Group {
  id: number;
  name: string;
  creator_id?: number;
  max_members: number;
  members?: GroupMember[];
  conversation_id?: number | null;
}
export interface Invitation {
  id: number;
  group_id: number;
  inviter_id?: number;
  invitee_id?: number;
  status: string;
  created_at?: string | null;
}
export interface Review { id: number; rating: number; comment?: string; }
export interface ReviewList { items: Review[]; average: number | null; count: number; }
export interface AdminUser { id: number; email: string; first_name?: string | null; last_name?: string | null; status: string; roles: string[]; created_at?: string | null; last_login_at?: string | null; }
export interface AdminProperty { id: number; owner_id: number; owner_name: string; owner_email: string; title: string; description: string; price: number; rooms: number; surface_m2?: number | null; address?: string | null; city_id: number; city_name: string; category_id: number; category_name: string; coliving_allowed: boolean; max_roommates: number; status: string; view_count: number; images: Img[]; rejection_reason?: string | null; created_at?: string | null; }
export interface AdminStats { users: number; active_users: number; suspended_users?: number; banned_users?: number; seekers: number; owners: number; properties: number; available_properties: number; pending_properties?: number; rejected_properties?: number; draft_properties?: number; suspended_properties?: number; rented_properties?: number; total_views?: number; groups: number; rental_requests: number; confirmed_rentals?: number; visits?: number; open_reports?: number; new_users_7d: number; messages_7d: number; paid_payments?: number; gross_payment_volume?: number; platform_commission_total?: number; }
export interface SavedSearch { id: number; name: string; filters: PropertyFilters; alert_active: boolean; }
export interface AppNotification { id: number; title: string; body?: string; is_read: boolean; type?: string; link?: string | null; created_at?: string; }