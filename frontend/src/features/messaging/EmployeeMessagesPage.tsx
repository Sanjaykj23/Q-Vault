import React, { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Lock, Plus, Send, Wifi, WifiOff } from 'lucide-react';
import { apiClient } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { QVaultWebSocketClient } from '../../services/websocket';
import type { Conversation, EmployeeMessage, EmployeeProfile } from '../../types';
import {
  AlertBanner,
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  Spinner,
} from '../../components/ui/primitives';
import { extractApiErrorMessage, formatDateTime } from '../../utils/format';

export const EmployeeMessagesPage: React.FC = () => {
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const [activeConvId, setActiveConvId] = useState<string>('');
  const [messageText, setMessageText] = useState('');
  const [wsConnected, setWsConnected] = useState(false);
  const [showNewModal, setShowNewModal] = useState(false);
  const [newTitle, setNewTitle] = useState('');
  const [newType, setNewType] = useState<'DIRECT' | 'GROUP' | 'DEPARTMENT'>('DIRECT');
  const [selectedPeers, setSelectedPeers] = useState<string[]>([]);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const convsQuery = useQuery({
    queryKey: ['employee-conversations'],
    queryFn: async () => (await apiClient.get<Conversation[]>('/messages')).data,
  });

  const employeesQuery = useQuery({
    queryKey: ['employee-directory'],
    queryFn: async () => (await apiClient.get<EmployeeProfile[]>('/employees')).data,
  });

  const selectedConvId = activeConvId || convsQuery.data?.[0]?.id || '';

  const messagesQuery = useQuery({
    queryKey: ['conversation-messages', selectedConvId],
    enabled: Boolean(selectedConvId),
    queryFn: async () =>
      (await apiClient.get<EmployeeMessage[]>(`/messages/${selectedConvId}`)).data,
  });

  useEffect(() => {
    const client = new QVaultWebSocketClient(
      '/ws/messages',
      (payload) => {
        if (payload.type === 'NEW_MESSAGE') {
          void queryClient.invalidateQueries({ queryKey: ['employee-conversations'] });
          if (selectedConvId) {
            void queryClient.invalidateQueries({
              queryKey: ['conversation-messages', selectedConvId],
            });
          }
        }
      },
      setWsConnected,
    );
    client.connect();
    return () => client.disconnect();
  }, [queryClient, selectedConvId]);

  const sendMutation = useMutation({
    mutationFn: async () =>
      (
        await apiClient.post<EmployeeMessage>('/messages', {
          conversation_id: selectedConvId,
          content: messageText.trim(),
          message_type: 'TEXT',
        })
      ).data,
    onSuccess: () => {
      setMessageText('');
      setErrMsg(null);
      void queryClient.invalidateQueries({ queryKey: ['conversation-messages', selectedConvId] });
      void queryClient.invalidateQueries({ queryKey: ['employee-conversations'] });
    },
    onError: (e) => setErrMsg(extractApiErrorMessage(e)),
  });

  const createConvMutation = useMutation({
    mutationFn: async () =>
      (
        await apiClient.post<Conversation>('/messages/conversations', {
          title: newTitle.trim(),
          conversation_type: newType,
          participant_ids: selectedPeers,
        })
      ).data,
    onSuccess: (conv) => {
      setShowNewModal(false);
      setNewTitle('');
      setSelectedPeers([]);
      setActiveConvId(conv.id);
      void queryClient.invalidateQueries({ queryKey: ['employee-conversations'] });
    },
    onError: (e) => setErrMsg(extractApiErrorMessage(e)),
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl font-bold text-[#111613]">
            Internal Encrypted Messaging
          </h1>
          <p className="text-xs text-[#58635B] mt-1">
            Server-Mediated AES-256-GCM encrypted channels (QKD excluded in Phase 1).
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge tone={wsConnected ? 'emerald' : 'amber'}>
            {wsConnected ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
            {wsConnected ? 'WebSocket Live' : 'Reconnecting'}
          </Badge>
          <Button variant="secondary" onClick={() => setShowNewModal((v) => !v)}>
            <Plus className="h-4 w-4" />
            New Channel
          </Button>
        </div>
      </div>

      {errMsg && <AlertBanner tone="error" message={errMsg} />}

      {showNewModal && (
        <Card className="p-5 space-y-3 border-[#1D4734]/40">
          <div className="font-display text-sm font-semibold text-[#111613]">
            Create Encrypted Channel
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <input
              type="text"
              placeholder="Channel title"
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              className="qv-input"
            />
            <select
              value={newType}
              onChange={(e) => setNewType(e.target.value as 'DIRECT' | 'GROUP' | 'DEPARTMENT')}
              className="qv-input"
            >
              <option value="DIRECT">DIRECT</option>
              <option value="GROUP">GROUP</option>
              <option value="DEPARTMENT">DEPARTMENT</option>
            </select>
          </div>
          <div className="flex flex-wrap gap-2">
            {employeesQuery.data
              ?.filter((e) => e.id !== user?.id)
              .map((emp) => {
                const selected = selectedPeers.includes(emp.id);
                return (
                  <button
                    type="button"
                    key={emp.id}
                    onClick={() =>
                      setSelectedPeers((prev) =>
                        selected ? prev.filter((id) => id !== emp.id) : [...prev, emp.id],
                      )
                    }
                    className={`rounded-xl border px-3 py-1.5 text-xs font-medium cursor-pointer ${
                      selected
                        ? 'border-[#1D4734] bg-[#1D4734] text-white'
                        : 'border-[#CFD7CE] bg-[#F7F8F5] text-[#111613] hover:bg-[#E4E8E3]'
                    }`}
                  >
                    {emp.full_name} ({emp.roles[0]})
                  </button>
                );
              })}
          </div>
          <div className="flex gap-2">
            <Button
              disabled={!newTitle.trim() || selectedPeers.length === 0}
              loading={createConvMutation.isPending}
              onClick={() => createConvMutation.mutate()}
            >
              Create Channel
            </Button>
            <Button variant="ghost" onClick={() => setShowNewModal(false)}>
              Cancel
            </Button>
          </div>
        </Card>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Conversation list */}
        <Card className="lg:col-span-1">
          <CardHeader title="Authorized Channels" />
          <div className="p-3 space-y-1.5 max-h-[520px] overflow-y-auto">
            {convsQuery.isLoading ? (
              <Spinner label="Loading channels..." />
            ) : !convsQuery.data?.length ? (
              <EmptyState title="No channels" description="Create a channel to begin messaging." />
            ) : (
              convsQuery.data.map((c) => (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => setActiveConvId(c.id)}
                  className={`w-full text-left rounded-xl p-3.5 border transition-colors cursor-pointer ${
                    c.id === selectedConvId
                      ? 'border-[#1D4734] bg-[#1D4734] text-white'
                      : 'border-[#DCE3DA] bg-[#F7F8F5] text-[#111613] hover:bg-[#E4E8E3]'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold truncate">{c.title}</span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                        c.id === selectedConvId
                          ? 'bg-[#E09B6B] text-[#111613]'
                          : 'bg-white text-[#58635B] border border-[#CFD7CE]'
                      }`}
                    >
                      {c.conversation_type}
                    </span>
                  </div>
                  <div
                    className={`mt-1 text-[11px] truncate ${
                      c.id === selectedConvId ? 'text-white/75' : 'text-[#58635B]'
                    }`}
                  >
                    {c.participant_names.join(', ')}
                  </div>
                </button>
              ))
            )}
          </div>
        </Card>

        {/* Message thread */}
        <Card className="lg:col-span-2 flex flex-col min-h-[520px]">
          <CardHeader
            title="Encrypted Thread"
            subtitle="Authenticated participant-only delivery · Key versioned per conversation"
            action={
              <Badge tone="blue">
                <Lock className="h-3 w-3" />
                Server-Mediated AES-256-GCM
              </Badge>
            }
          />
          <div className="flex-1 p-5 space-y-3 overflow-y-auto max-h-[420px] bg-[#FAFBF9]">
            {messagesQuery.isLoading ? (
              <Spinner label="Decrypting messages..." />
            ) : !messagesQuery.data?.length ? (
              <EmptyState
                title="No messages in this channel"
                description="Send the first AES-256-GCM encrypted message below."
              />
            ) : (
              messagesQuery.data.map((m) => {
                const mine = m.sender_id === user?.id;
                return (
                  <div key={m.id} className={`flex flex-col ${mine ? 'items-end' : 'items-start'}`}>
                    <div
                      className={`max-w-lg rounded-2xl border px-4 py-3 text-sm ${
                        mine
                          ? 'border-[#1D4734] bg-[#1D4734] text-white'
                          : 'border-[#D5DDD3] bg-white text-[#111613]'
                      }`}
                    >
                      <div
                        className={`flex items-center gap-2 text-[11px] mb-1 ${
                          mine ? 'text-white/75' : 'text-[#58635B]'
                        }`}
                      >
                        <span className="font-semibold">{m.sender_name}</span>
                        <span>· {formatDateTime(m.created_at)}</span>
                      </div>
                      <p className="leading-relaxed">{m.content}</p>
                      <div
                        className={`mt-1.5 text-[10px] font-mono ${
                          mine ? 'text-[#E09B6B]' : 'text-[#58635B]'
                        }`}
                      >
                        {m.encryption_mode} · Read by {m.read_by.length}
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>

          {selectedConvId && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (messageText.trim()) sendMutation.mutate();
              }}
              className="border-t border-[#E5EAE3] bg-white p-4 flex gap-2 rounded-b-2xl"
            >
              <input
                type="text"
                value={messageText}
                onChange={(e) => setMessageText(e.target.value)}
                placeholder="Write an internal operational message..."
                className="qv-input flex-1"
              />
              <Button type="submit" loading={sendMutation.isPending}>
                <Send className="h-4 w-4" />
                Send
              </Button>
            </form>
          )}
        </Card>
      </div>
    </div>
  );
};
