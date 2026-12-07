import React, { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  AppIcon,
  Button,
  ErrorState,
  Input,
  LoadingState,
  Modal,
  PageContainer,
  SectionHeading,
  Select,
  StatusBadge,
  TableCard,
  Toast,
} from '@vyasa/ui';
import { AdminLayout } from '../../components/AdminLayout';
import { ConfirmDialog } from '../../../components/common/ConfirmDialog';
import { contactUsAdminService } from '../../services/contactUsAdminService';
import {
  EnquiryStatus,
  WebsiteContact,
  WebsiteEnquiry,
} from '../../../types/contactUs';
import './ContactUsManagementPage.css';

type ActiveTab = 'contacts' | 'enquiries';

interface ContactFormState {
  name: string;
  designation: string;
  email: string;
  display_order: string;
  is_active: boolean;
}

const INITIAL_CONTACT_FORM: ContactFormState = {
  name: '',
  designation: '',
  email: '',
  display_order: '0',
  is_active: true,
};

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const ENQUIRY_STATUS_LABELS: Record<EnquiryStatus, string> = {
  NEW: 'New',
  IN_PROGRESS: 'In Progress',
  RESOLVED: 'Resolved',
};

const ENQUIRY_STATUS_TONES: Record<EnquiryStatus, 'warning' | 'info' | 'success'> = {
  NEW: 'warning',
  IN_PROGRESS: 'info',
  RESOLVED: 'success',
};

function formatDateTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString('en-IN', {
      dateStyle: 'medium',
      timeStyle: 'short',
    });
  } catch {
    return iso;
  }
}

export const ContactUsManagementPage: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialTab: ActiveTab =
    searchParams.get('tab') === 'enquiries' ? 'enquiries' : 'contacts';
  const [activeTab, setActiveTab] = useState<ActiveTab>(initialTab);

  // Toast feedback
  const [toast, setToast] = useState<{
    title: string;
    message: string;
    variant: 'success' | 'danger' | 'info';
  } | null>(null);

  // ---------------------------------------------------------------------------
  // Tab A: Official Contacts State
  // ---------------------------------------------------------------------------
  const [contacts, setContacts] = useState<WebsiteContact[]>([]);
  const [contactsLoading, setContactsLoading] = useState<boolean>(true);
  const [contactsError, setContactsError] = useState<string | null>(null);
  const [contactSearchInput, setContactSearchInput] = useState<string>('');
  const [appliedContactSearch, setAppliedContactSearch] = useState<string>('');

  const [contactModalOpen, setContactModalOpen] = useState<boolean>(false);
  const [editingContact, setEditingContact] = useState<WebsiteContact | null>(null);
  const [contactForm, setContactForm] = useState<ContactFormState>(INITIAL_CONTACT_FORM);
  const [contactFormErrors, setContactFormErrors] = useState<Record<string, string>>({});
  const [contactSaving, setContactSaving] = useState<boolean>(false);

  const [deleteContactTarget, setDeleteContactTarget] = useState<WebsiteContact | null>(null);
  const [deleteContactLoading, setDeleteContactLoading] = useState<boolean>(false);

  // ---------------------------------------------------------------------------
  // Tab B: Enquiries State
  // ---------------------------------------------------------------------------
  const [enquiries, setEnquiries] = useState<WebsiteEnquiry[]>([]);
  const [enquiriesTotal, setEnquiriesTotal] = useState<number>(0);
  const [enquiriesNewCount, setEnquiriesNewCount] = useState<number>(0);
  const [enquiriesLoading, setEnquiriesLoading] = useState<boolean>(true);
  const [enquiriesError, setEnquiriesError] = useState<string | null>(null);

  const [enquirySearchInput, setEnquirySearchInput] = useState<string>('');
  const [appliedEnquirySearch, setAppliedEnquirySearch] = useState<string>('');
  const [statusFilter, setStatusFilter] = useState<EnquiryStatus | ''>('');
  const [sortOrder, setSortOrder] = useState<'desc' | 'asc'>('desc');
  const [page, setPage] = useState<number>(1);
  const pageSize = 15;

  const [selectedEnquiry, setSelectedEnquiry] = useState<WebsiteEnquiry | null>(null);
  const [statusUpdatingId, setStatusUpdatingId] = useState<string | null>(null);
  const [deleteEnquiryTarget, setDeleteEnquiryTarget] = useState<WebsiteEnquiry | null>(null);
  const [deleteEnquiryLoading, setDeleteEnquiryLoading] = useState<boolean>(false);

  const handleTabSwitch = (tab: ActiveTab) => {
    setActiveTab(tab);
    setSearchParams(tab === 'enquiries' ? { tab: 'enquiries' } : {});
  };

  // ---------------------------------------------------------------------------
  // Data Loaders
  // ---------------------------------------------------------------------------
  const loadContacts = useCallback(async () => {
    setContactsLoading(true);
    setContactsError(null);
    try {
      const data = await contactUsAdminService.listContacts(appliedContactSearch);
      setContacts(data);
    } catch (err) {
      setContactsError(
        err instanceof Error ? err.message : 'Failed to load official contacts.'
      );
    } finally {
      setContactsLoading(false);
    }
  }, [appliedContactSearch]);

  const loadEnquiries = useCallback(async () => {
    setEnquiriesLoading(true);
    setEnquiriesError(null);
    try {
      const res = await contactUsAdminService.listEnquiries({
        skip: (page - 1) * pageSize,
        limit: pageSize,
        search: appliedEnquirySearch,
        status: statusFilter,
        sort_order: sortOrder,
      });
      setEnquiries(res.items);
      setEnquiriesTotal(res.total);
      setEnquiriesNewCount(res.new_count);
    } catch (err) {
      setEnquiriesError(
        err instanceof Error ? err.message : 'Failed to load visitor enquiries.'
      );
    } finally {
      setEnquiriesLoading(false);
    }
  }, [page, appliedEnquirySearch, statusFilter, sortOrder]);

  useEffect(() => {
    let cancelled = false;
    void Promise.resolve().then(() => {
      if (!cancelled) {
        void loadContacts();
      }
    });
    return () => {
      cancelled = true;
    };
  }, [loadContacts]);

  useEffect(() => {
    let cancelled = false;
    void Promise.resolve().then(() => {
      if (!cancelled) {
        void loadEnquiries();
      }
    });
    return () => {
      cancelled = true;
    };
  }, [loadEnquiries]);

  // ---------------------------------------------------------------------------
  // Official Contacts Handlers
  // ---------------------------------------------------------------------------
  const openCreateContactModal = () => {
    setEditingContact(null);
    const nextOrder =
      contacts.length > 0
        ? Math.max(...contacts.map((c) => c.display_order)) + 1
        : 1;
    setContactForm({
      ...INITIAL_CONTACT_FORM,
      display_order: String(nextOrder),
    });
    setContactFormErrors({});
    setContactModalOpen(true);
  };

  const openEditContactModal = (contact: WebsiteContact) => {
    setEditingContact(contact);
    setContactForm({
      name: contact.name,
      designation: contact.designation,
      email: contact.email,
      display_order: String(contact.display_order),
      is_active: contact.is_active,
    });
    setContactFormErrors({});
    setContactModalOpen(true);
  };

  const handleSaveContact = async (e: React.FormEvent) => {
    e.preventDefault();
    if (contactSaving) return;

    const errors: Record<string, string> = {};
    const name = contactForm.name.trim();
    const designation = contactForm.designation.trim();
    const email = contactForm.email.trim();
    const orderNum = Number(contactForm.display_order);

    if (name.length < 2 || name.length > 150) {
      errors.name = 'Name must be between 2 and 150 characters.';
    }
    if (designation.length < 2 || designation.length > 200) {
      errors.designation = 'Designation must be between 2 and 200 characters.';
    }
    if (!EMAIL_PATTERN.test(email)) {
      errors.email = 'Please enter a valid official email address.';
    }
    if (!Number.isInteger(orderNum) || orderNum < 0 || orderNum > 10000) {
      errors.display_order = 'Display order must be a whole number between 0 and 10000.';
    }

    if (Object.keys(errors).length > 0) {
      setContactFormErrors(errors);
      return;
    }

    setContactSaving(true);
    try {
      if (editingContact) {
        await contactUsAdminService.updateContact(editingContact.id, {
          name,
          designation,
          email,
          display_order: orderNum,
          is_active: contactForm.is_active,
        });
        setToast({
          title: 'Contact Updated',
          message: `"${name}" has been updated.`,
          variant: 'success',
        });
      } else {
        await contactUsAdminService.createContact({
          name,
          designation,
          email,
          display_order: orderNum,
          is_active: contactForm.is_active,
        });
        setToast({
          title: 'Contact Added',
          message: `"${name}" has been added to Official Contacts.`,
          variant: 'success',
        });
      }
      setContactModalOpen(false);
      await loadContacts();
    } catch (err) {
      setToast({
        title: 'Save Failed',
        message: err instanceof Error ? err.message : 'Unable to save official contact.',
        variant: 'danger',
      });
    } finally {
      setContactSaving(false);
    }
  };

  const handleToggleContactActive = async (contact: WebsiteContact) => {
    try {
      await contactUsAdminService.updateContact(contact.id, {
        is_active: !contact.is_active,
      });
      setToast({
        title: contact.is_active ? 'Contact Deactivated' : 'Contact Activated',
        message: `"${contact.name}" is now ${contact.is_active ? 'hidden from' : 'visible on'} the public Contact Us page.`,
        variant: 'success',
      });
      await loadContacts();
    } catch (err) {
      setToast({
        title: 'Update Failed',
        message: err instanceof Error ? err.message : 'Unable to update contact status.',
        variant: 'danger',
      });
    }
  };

  const handleConfirmDeleteContact = async () => {
    if (!deleteContactTarget) return;
    setDeleteContactLoading(true);
    try {
      await contactUsAdminService.deleteContact(deleteContactTarget.id);
      setToast({
        title: 'Contact Deleted',
        message: `"${deleteContactTarget.name}" has been removed.`,
        variant: 'success',
      });
      setDeleteContactTarget(null);
      await loadContacts();
    } catch (err) {
      setToast({
        title: 'Delete Failed',
        message: err instanceof Error ? err.message : 'Unable to delete contact.',
        variant: 'danger',
      });
    } finally {
      setDeleteContactLoading(false);
    }
  };

  // ---------------------------------------------------------------------------
  // Enquiries Handlers
  // ---------------------------------------------------------------------------
  const handleEnquiryStatusChange = async (
    enquiry: WebsiteEnquiry,
    nextStatus: EnquiryStatus
  ) => {
    if (enquiry.status === nextStatus) return;
    setStatusUpdatingId(enquiry.id);
    try {
      const updated = await contactUsAdminService.updateEnquiryStatus(
        enquiry.id,
        nextStatus
      );
      setEnquiries((prev) =>
        prev.map((item) => (item.id === updated.id ? updated : item))
      );
      if (selectedEnquiry?.id === updated.id) {
        setSelectedEnquiry(updated);
      }
      setToast({
        title: 'Status Updated',
        message: `Enquiry marked as ${ENQUIRY_STATUS_LABELS[nextStatus]}.`,
        variant: 'success',
      });
      await loadEnquiries();
    } catch (err) {
      setToast({
        title: 'Status Update Failed',
        message: err instanceof Error ? err.message : 'Unable to update enquiry status.',
        variant: 'danger',
      });
    } finally {
      setStatusUpdatingId(null);
    }
  };

  const handleConfirmDeleteEnquiry = async () => {
    if (!deleteEnquiryTarget) return;
    setDeleteEnquiryLoading(true);
    try {
      await contactUsAdminService.deleteEnquiry(deleteEnquiryTarget.id);
      setToast({
        title: 'Enquiry Deleted',
        message: `Enquiry from "${deleteEnquiryTarget.name}" has been deleted.`,
        variant: 'success',
      });
      if (selectedEnquiry?.id === deleteEnquiryTarget.id) {
        setSelectedEnquiry(null);
      }
      setDeleteEnquiryTarget(null);
      await loadEnquiries();
    } catch (err) {
      setToast({
        title: 'Delete Failed',
        message: err instanceof Error ? err.message : 'Unable to delete enquiry.',
        variant: 'danger',
      });
    } finally {
      setDeleteEnquiryLoading(false);
    }
  };

  const totalPages = Math.max(1, Math.ceil(enquiriesTotal / pageSize));

  return (
    <AdminLayout>
      <PageContainer>
        <div className="vyasa-sadmin-contact-page">
          <SectionHeading
            title="Website Management — Contact Us"
            description="Manage official institutional contacts displayed publicly and triage incoming visitor enquiries."
          />

          {toast && (
            <Toast
              title={toast.title}
              message={toast.message}
              variant={toast.variant}
              onClose={() => setToast(null)}
            />
          )}

          {/* Summary Metrics */}
          <div className="vyasa-sadmin-metrics">
            <div className="vyasa-sadmin-metric-card">
              <div className="vyasa-sadmin-metric-label">Total Enquiries</div>
              <div className="vyasa-sadmin-metric-value">{enquiriesTotal}</div>
            </div>
            <div className="vyasa-sadmin-metric-card">
              <div className="vyasa-sadmin-metric-label">New / Unprocessed</div>
              <div className="vyasa-sadmin-metric-value">{enquiriesNewCount}</div>
            </div>
            <div className="vyasa-sadmin-metric-card">
              <div className="vyasa-sadmin-metric-label">Official Contacts</div>
              <div className="vyasa-sadmin-metric-value">{contacts.length}</div>
            </div>
          </div>

          {/* Navigation Tabs */}
          <div className="vyasa-sadmin-tabs" role="tablist" aria-label="Contact Us Management">
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'contacts'}
              className={`vyasa-sadmin-tab ${activeTab === 'contacts' ? 'is-active' : ''}`}
              onClick={() => handleTabSwitch('contacts')}
            >
              <AppIcon name="users" size={16} />
              <span>Official Contacts</span>
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === 'enquiries'}
              className={`vyasa-sadmin-tab ${activeTab === 'enquiries' ? 'is-active' : ''}`}
              onClick={() => handleTabSwitch('enquiries')}
            >
              <AppIcon name="mail" size={16} />
              <span>Enquiries</span>
              {enquiriesNewCount > 0 && (
                <span className="vyasa-sadmin-tab-badge" aria-label={`${enquiriesNewCount} new enquiries`}>
                  {enquiriesNewCount}
                </span>
              )}
            </button>
          </div>

          {/* ================================================================= */}
          {/* TAB A: OFFICIAL CONTACTS                                          */}
          {/* ================================================================= */}
          {activeTab === 'contacts' && (
            <TableCard
              title="Official Contacts Directory"
              subtitle="Active contacts appear on the public /contact-us page sorted by Display Order."
              loading={contactsLoading}
              isEmpty={!contactsLoading && !contactsError && contacts.length === 0}
              emptyTitle="No official contacts configured"
              emptyDescription="Add an authorized VYASAᴺ contact person to display on the public Contact Us page."
              emptyAction={
                <Button variant="primary" onClick={openCreateContactModal}>
                  Add Official Contact
                </Button>
              }
              headerActions={
                <Button variant="primary" onClick={openCreateContactModal}>
                  + Add Contact
                </Button>
              }
            >
              <div className="vyasa-sadmin-toolbar">
                <form
                  className="vyasa-sadmin-toolbar-filters"
                  onSubmit={(e) => {
                    e.preventDefault();
                    setAppliedContactSearch(contactSearchInput);
                  }}
                >
                  <Input
                    label="Search Contacts"
                    placeholder="Name, designation, or email..."
                    containerClassName="vyasa-sadmin-search-field"
                    value={contactSearchInput}
                    onChange={(e) => setContactSearchInput(e.target.value)}
                  />
                  <div className="vyasa-sadmin-toolbar-actions">
                    <Button type="submit" variant="outline">
                      Search
                    </Button>
                    {appliedContactSearch && (
                      <Button
                        type="button"
                        variant="ghost"
                        onClick={() => {
                          setContactSearchInput('');
                          setAppliedContactSearch('');
                        }}
                      >
                        Clear
                      </Button>
                    )}
                  </div>
                </form>
              </div>

              {contactsError ? (
                <ErrorState
                  title="Error loading contacts"
                  message={contactsError}
                  onRetry={loadContacts}
                />
              ) : contactsLoading ? (
                <LoadingState message="Loading contacts..." />
              ) : (
                <div className="vyasa-sadmin-table-wrap">
                  <table className="vyasa-sadmin-table">
                    <thead>
                      <tr>
                        <th>Order</th>
                        <th>Name</th>
                        <th>Designation</th>
                        <th>Official Email</th>
                        <th>Status</th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {contacts.map((contact) => (
                        <tr key={contact.id}>
                          <td>{contact.display_order}</td>
                          <td>
                            <strong>{contact.name}</strong>
                          </td>
                          <td>{contact.designation}</td>
                          <td>
                            <a
                              href={`mailto:${contact.email}`}
                              className="vyasa-sadmin-email-link"
                            >
                              {contact.email}
                            </a>
                          </td>
                          <td>
                            <StatusBadge
                              label={contact.is_active ? 'Active' : 'Inactive'}
                              variant={contact.is_active ? 'success' : 'neutral'}
                            />
                          </td>
                          <td>
                            <div className="vyasa-sadmin-row-actions">
                              <Button
                                variant="outline"
                                size="sm"
                                onClick={() => openEditContactModal(contact)}
                              >
                                Edit
                              </Button>
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => handleToggleContactActive(contact)}
                              >
                                {contact.is_active ? 'Deactivate' : 'Activate'}
                              </Button>
                              <Button
                                variant="outline"
                                size="sm"
                                style={{ color: '#dc2626', borderColor: '#fecaca' }}
                                onClick={() => setDeleteContactTarget(contact)}
                              >
                                Delete
                              </Button>
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </TableCard>
          )}

          {/* ================================================================= */}
          {/* TAB B: ENQUIRIES                                                  */}
          {/* ================================================================= */}
          {activeTab === 'enquiries' && (
            <TableCard
              title="Visitor Enquiries"
              subtitle="Review and manage enquiries submitted from the public Contact Us form."
              loading={enquiriesLoading}
              isEmpty={!enquiriesLoading && !enquiriesError && enquiries.length === 0}
              emptyTitle="No enquiries found"
              emptyDescription={
                appliedEnquirySearch || statusFilter
                  ? 'No enquiries match your current search or filter criteria.'
                  : 'No visitor enquiries have been submitted yet.'
              }
            >
              <div className="vyasa-sadmin-toolbar">
                <form
                  className="vyasa-sadmin-toolbar-filters"
                  onSubmit={(e) => {
                    e.preventDefault();
                    setPage(1);
                    setAppliedEnquirySearch(enquirySearchInput);
                  }}
                >
                  <Input
                    label="Search Enquiries"
                    placeholder="Visitor name, email, or subject..."
                    containerClassName="vyasa-sadmin-search-field"
                    value={enquirySearchInput}
                    onChange={(e) => setEnquirySearchInput(e.target.value)}
                  />
                  <Select
                    label="Status"
                    containerClassName="vyasa-sadmin-filter-field"
                    value={statusFilter}
                    onChange={(e) => {
                      setPage(1);
                      setStatusFilter(e.target.value as EnquiryStatus | '');
                    }}
                    options={[
                      { value: '', label: 'All Statuses' },
                      { value: 'NEW', label: 'New' },
                      { value: 'IN_PROGRESS', label: 'In Progress' },
                      { value: 'RESOLVED', label: 'Resolved' },
                    ]}
                  />
                  <Select
                    label="Sort by Date"
                    containerClassName="vyasa-sadmin-filter-field"
                    value={sortOrder}
                    onChange={(e) => {
                      setPage(1);
                      setSortOrder(e.target.value as 'asc' | 'desc');
                    }}
                    options={[
                      { value: 'desc', label: 'Newest First' },
                      { value: 'asc', label: 'Oldest First' },
                    ]}
                  />
                  <div className="vyasa-sadmin-toolbar-actions">
                    <Button type="submit" variant="outline">
                      Search
                    </Button>
                    {(appliedEnquirySearch || statusFilter) && (
                      <Button
                        type="button"
                        variant="ghost"
                        onClick={() => {
                          setEnquirySearchInput('');
                          setAppliedEnquirySearch('');
                          setStatusFilter('');
                          setPage(1);
                        }}
                      >
                        Reset
                      </Button>
                    )}
                  </div>
                </form>
              </div>

              {enquiriesError ? (
                <ErrorState
                  title="Error loading enquiries"
                  message={enquiriesError}
                  onRetry={loadEnquiries}
                />
              ) : enquiriesLoading ? (
                <LoadingState message="Loading enquiries..." />
              ) : (
                <>
                  <div className="vyasa-sadmin-table-wrap">
                    <table className="vyasa-sadmin-table">
                      <thead>
                        <tr>
                          <th>Visitor Name</th>
                          <th>Email</th>
                          <th>Subject</th>
                          <th>Submitted</th>
                          <th>Status</th>
                          <th>Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {enquiries.map((enquiry) => (
                          <tr key={enquiry.id}>
                            <td>
                              <strong>{enquiry.name}</strong>
                            </td>
                            <td>
                              <a
                                href={`mailto:${enquiry.email}`}
                                className="vyasa-sadmin-email-link"
                              >
                                {enquiry.email}
                              </a>
                            </td>
                            <td>{enquiry.subject}</td>
                            <td>{formatDateTime(enquiry.created_at)}</td>
                            <td>
                              <StatusBadge
                                label={ENQUIRY_STATUS_LABELS[enquiry.status]}
                                variant={ENQUIRY_STATUS_TONES[enquiry.status]}
                              />
                            </td>
                            <td>
                              <div className="vyasa-sadmin-row-actions">
                                <Button
                                  variant="outline"
                                  size="sm"
                                  onClick={() => setSelectedEnquiry(enquiry)}
                                >
                                  View Details
                                </Button>
                                <select
                                  className="vyasa-sadmin-inline-select"
                                  aria-label={`Change status for ${enquiry.subject}`}
                                  value={enquiry.status}
                                  disabled={statusUpdatingId === enquiry.id}
                                  onChange={(e) =>
                                    handleEnquiryStatusChange(
                                      enquiry,
                                      e.target.value as EnquiryStatus
                                    )
                                  }
                                >
                                  <option value="NEW">New</option>
                                  <option value="IN_PROGRESS">In Progress</option>
                                  <option value="RESOLVED">Resolved</option>
                                </select>
                                <Button
                                  variant="outline"
                                  size="sm"
                                  style={{ color: '#dc2626', borderColor: '#fecaca' }}
                                  onClick={() => setDeleteEnquiryTarget(enquiry)}
                                >
                                  Delete
                                </Button>
                              </div>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>

                  {enquiriesTotal > pageSize && (
                    <div className="vyasa-sadmin-pagination">
                      <span>
                        Showing {(page - 1) * pageSize + 1}–
                        {Math.min(page * pageSize, enquiriesTotal)} of {enquiriesTotal}{' '}
                        enquiries
                      </span>
                      <div className="vyasa-sadmin-row-actions">
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={page <= 1}
                          onClick={() => setPage((p) => Math.max(1, p - 1))}
                        >
                          Previous
                        </Button>
                        <span>
                          Page {page} of {totalPages}
                        </span>
                        <Button
                          variant="outline"
                          size="sm"
                          disabled={page >= totalPages}
                          onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                        >
                          Next
                        </Button>
                      </div>
                    </div>
                  )}
                </>
              )}
            </TableCard>
          )}
        </div>

        {/* ================================================================= */}
        {/* MODAL: ADD / EDIT OFFICIAL CONTACT                                */}
        {/* ================================================================= */}
        <Modal
          isOpen={contactModalOpen}
          onClose={() => !contactSaving && setContactModalOpen(false)}
          title={editingContact ? 'Edit Official Contact' : 'Add Official Contact'}
          className="vyasa-modal--md"
          footer={
            <div style={{ display: 'flex', gap: '0.75rem', justifyContent: 'flex-end' }}>
              <Button
                type="button"
                variant="ghost"
                disabled={contactSaving}
                onClick={() => setContactModalOpen(false)}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                form="official-contact-form"
                variant="primary"
                disabled={contactSaving}
              >
                {contactSaving
                  ? 'Saving...'
                  : editingContact
                  ? 'Save Changes'
                  : 'Create Contact'}
              </Button>
            </div>
          }
        >
          <form
            id="official-contact-form"
            className="vyasa-sadmin-modal-form"
            onSubmit={handleSaveContact}
            noValidate
          >
            <Input
              label="Full Name"
              required
              maxLength={150}
              value={contactForm.name}
              onChange={(e) => {
                setContactForm((p) => ({ ...p, name: e.target.value }));
                setContactFormErrors((p) => ({ ...p, name: '' }));
              }}
              error={contactFormErrors.name}
            />
            <Input
              label="Official Designation"
              required
              maxLength={200}
              value={contactForm.designation}
              onChange={(e) => {
                setContactForm((p) => ({ ...p, designation: e.target.value }));
                setContactFormErrors((p) => ({ ...p, designation: '' }));
              }}
              error={contactFormErrors.designation}
            />
            <Input
              label="Official Email Address"
              type="email"
              required
              maxLength={255}
              value={contactForm.email}
              onChange={(e) => {
                setContactForm((p) => ({ ...p, email: e.target.value }));
                setContactFormErrors((p) => ({ ...p, email: '' }));
              }}
              error={contactFormErrors.email}
            />
            <Input
              label="Display Order"
              type="number"
              required
              min={0}
              max={10000}
              hint="Lower numbers appear first on the public Contact Us page."
              value={contactForm.display_order}
              onChange={(e) => {
                setContactForm((p) => ({ ...p, display_order: e.target.value }));
                setContactFormErrors((p) => ({ ...p, display_order: '' }));
              }}
              error={contactFormErrors.display_order}
            />
            <label className="vyasa-sadmin-checkbox-row">
              <input
                type="checkbox"
                checked={contactForm.is_active}
                onChange={(e) =>
                  setContactForm((p) => ({ ...p, is_active: e.target.checked }))
                }
              />
              <span>Active (visible on public Contact Us page)</span>
            </label>
          </form>
        </Modal>

        {/* ================================================================= */}
        {/* MODAL: ENQUIRY DETAILS                                            */}
        {/* ================================================================= */}
        <Modal
          isOpen={Boolean(selectedEnquiry)}
          onClose={() => setSelectedEnquiry(null)}
          title="Visitor Enquiry Details"
          className="vyasa-modal--md"
          footer={
            selectedEnquiry && (
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  width: '100%',
                  gap: '0.75rem',
                }}
              >
                <Button
                  type="button"
                  variant="outline"
                  style={{ color: '#dc2626', borderColor: '#fecaca' }}
                  onClick={() => setDeleteEnquiryTarget(selectedEnquiry)}
                >
                  Delete Enquiry
                </Button>
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setSelectedEnquiry(null)}
                >
                  Close
                </Button>
              </div>
            )
          }
        >
          {selectedEnquiry && (
            <div className="vyasa-sadmin-enquiry-detail">
              <div className="vyasa-sadmin-enquiry-meta">
                <div>
                  <div className="vyasa-sadmin-enquiry-meta-label">Visitor Name</div>
                  <div>
                    <strong>{selectedEnquiry.name}</strong>
                  </div>
                </div>
                <div>
                  <div className="vyasa-sadmin-enquiry-meta-label">Email Address</div>
                  <div>
                    <a
                      href={`mailto:${selectedEnquiry.email}`}
                      className="vyasa-sadmin-email-link"
                    >
                      {selectedEnquiry.email}
                    </a>
                  </div>
                </div>
                <div>
                  <div className="vyasa-sadmin-enquiry-meta-label">Submitted At</div>
                  <div>{formatDateTime(selectedEnquiry.created_at)}</div>
                </div>
                <div>
                  <div className="vyasa-sadmin-enquiry-meta-label">Current Status</div>
                  <div style={{ marginTop: '0.25rem' }}>
                    <Select
                      aria-label="Update enquiry status"
                      value={selectedEnquiry.status}
                      disabled={statusUpdatingId === selectedEnquiry.id}
                      onChange={(e) =>
                        handleEnquiryStatusChange(
                          selectedEnquiry,
                          e.target.value as EnquiryStatus
                        )
                      }
                      options={[
                        { value: 'NEW', label: 'New' },
                        { value: 'IN_PROGRESS', label: 'In Progress' },
                        { value: 'RESOLVED', label: 'Resolved' },
                      ]}
                    />
                  </div>
                </div>
              </div>

              <div>
                <div className="vyasa-sadmin-enquiry-meta-label">Subject</div>
                <div style={{ fontWeight: 600, fontSize: '1rem', color: '#0f2b48' }}>
                  {selectedEnquiry.subject}
                </div>
              </div>

              <div>
                <div className="vyasa-sadmin-enquiry-meta-label">Message</div>
                <div className="vyasa-sadmin-enquiry-message-box">
                  {selectedEnquiry.message}
                </div>
              </div>
            </div>
          )}
        </Modal>

        {/* ================================================================= */}
        {/* CONFIRMATION DIALOGS                                              */}
        {/* ================================================================= */}
        <ConfirmDialog
          isOpen={Boolean(deleteContactTarget)}
          onClose={() => !deleteContactLoading && setDeleteContactTarget(null)}
          onConfirm={handleConfirmDeleteContact}
          title="Delete Official Contact"
          message="Are you sure you want to permanently remove this official contact from the directory?"
          affectedRecord={
            deleteContactTarget
              ? `${deleteContactTarget.name} (${deleteContactTarget.email})`
              : undefined
          }
          variant="danger"
          confirmLabel="Delete Contact"
          isIrreversible
          loading={deleteContactLoading}
        />

        <ConfirmDialog
          isOpen={Boolean(deleteEnquiryTarget)}
          onClose={() => !deleteEnquiryLoading && setDeleteEnquiryTarget(null)}
          onConfirm={handleConfirmDeleteEnquiry}
          title="Delete Visitor Enquiry"
          message="Are you sure you want to permanently delete this visitor enquiry?"
          affectedRecord={
            deleteEnquiryTarget
              ? `${deleteEnquiryTarget.subject} — ${deleteEnquiryTarget.name}`
              : undefined
          }
          variant="danger"
          confirmLabel="Delete Enquiry"
          isIrreversible
          loading={deleteEnquiryLoading}
        />
      </PageContainer>
    </AdminLayout>
  );
};

export default ContactUsManagementPage;
