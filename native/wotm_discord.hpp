// wotm_discord.hpp: cliente do Rich Presence do Discord, sem SDK (NATIVE.md, "Discord Rich Presence"). Fala com o Discord aberto na
// mesma maquina pelo canal local dele (pipe discord-ipc-N no Windows, socket Unix no Linux): quadros de {opcode, tamanho, JSON}.
// Quem sabe o que o jogo esta fazendo e o native/runtime/wotm_discord.inc, que chama o set(); tudo que bloqueia (abrir, ler, gravar)
// fica numa thread propria. Sem o Discord aberto a thread tenta de novo de tempos em tempos.
#pragma once

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <mutex>
#include <string>
#include <thread>

#include "wotm_settings.hpp"

#ifdef _WIN32
// Sem windows.h (briga com os nomes do raylib): so o que o pipe usa
extern "C" __declspec(dllimport) void *__stdcall CreateFileA(const char *name, unsigned long access, unsigned long share, void *security,
                                                             unsigned long disposition, unsigned long flags, void *templ);
extern "C" __declspec(dllimport) int __stdcall ReadFile(void *h, void *buf, unsigned long n, unsigned long *got, void *ov);
extern "C" __declspec(dllimport) int __stdcall WriteFile(void *h, const void *buf, unsigned long n, unsigned long *put, void *ov);
extern "C" __declspec(dllimport) int __stdcall PeekNamedPipe(void *h, void *buf, unsigned long n, unsigned long *got, unsigned long *avail,
                                                             unsigned long *left);
extern "C" __declspec(dllimport) int __stdcall CloseHandle(void *h);
extern "C" __declspec(dllimport) unsigned long __stdcall GetCurrentProcessId();
#else
#include <poll.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
#endif

namespace wotm::discord
{
inline constexpr const char *kAppId = "1577151856826654843";   // "War of the Monsters" no portal de desenvolvedores (publico)

struct Presence
{
    std::string details, state;   // as duas linhas do cartao
    int64_t start = 0;            // inicio do tempo decorrido (segundos Unix)
    // Imagens: nomes no Art Assets do portal e o texto de quando o mouse para em cima; vazio = o icone do app
    std::string large, largeText, small, smallText;
    bool operator==(const Presence &o) const
    {
        return details == o.details && state == o.state && start == o.start && large == o.large && largeText == o.largeText &&
               small == o.small && smallText == o.smallText;
    }
};

// O canal: abre, grava tudo, le sem bloquear
class Pipe
{
public:
    bool open()
    {
        for (int i = 0; i < 10; ++i)
        {
            const std::string name = "discord-ipc-" + std::to_string(i);
#ifdef _WIN32
            void *h = CreateFileA(("\\\\.\\pipe\\" + name).c_str(), 0xC0000000ul /* ler e gravar */, 0, nullptr, 3 /* OPEN_EXISTING */, 0, nullptr);
            if (h != reinterpret_cast<void *>(intptr_t(-1)))
            {
                m_h = h;
                return true;
            }
#else
            std::string dir = "/tmp";
            for (const char *v : {"XDG_RUNTIME_DIR", "TMPDIR", "TMP", "TEMP"})
                if (const char *e = std::getenv(v); e && *e)
                {
                    dir = e;
                    break;
                }
            for (const char *sub : {"/", "/app/com.discordapp.Discord/", "/snap.discord/"})   // normal, Flatpak e Snap
            {
                sockaddr_un a{};
                a.sun_family = AF_UNIX;
                const std::string path = dir + sub + name;
                if (path.size() >= sizeof(a.sun_path))
                    continue;
                std::memcpy(a.sun_path, path.c_str(), path.size() + 1);
                const int fd = ::socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
                if (fd < 0)
                    continue;
                if (::connect(fd, reinterpret_cast<const sockaddr *>(&a), sizeof(a)) == 0)
                {
                    m_fd = fd;
                    return true;
                }
                ::close(fd);
            }
#endif
        }
        return false;
    }
    void close()
    {
#ifdef _WIN32
        if (m_h)
            CloseHandle(m_h);
        m_h = nullptr;
#else
        if (m_fd >= 0)
            ::close(m_fd);
        m_fd = -1;
#endif
    }
    bool write(const std::string &b)
    {
        for (size_t at = 0; at < b.size();)
        {
#ifdef _WIN32
            unsigned long n = 0;
            if (!WriteFile(m_h, b.data() + at, static_cast<unsigned long>(b.size() - at), &n, nullptr) || !n)
                return false;
#else
            const ssize_t n = ::send(m_fd, b.data() + at, b.size() - at, MSG_NOSIGNAL);
            if (n <= 0)
                return false;
#endif
            at += static_cast<size_t>(n);
        }
        return true;
    }
    // Junta a `out` o que ja chegou; false = o canal caiu
    bool read(std::string &out)
    {
        char buf[4096];
        for (;;)
        {
#ifdef _WIN32
            unsigned long avail = 0, n = 0;
            if (!PeekNamedPipe(m_h, nullptr, 0, nullptr, &avail, nullptr))
                return false;
            if (!avail)
                return true;
            if (!ReadFile(m_h, buf, std::min<unsigned long>(avail, sizeof(buf)), &n, nullptr) || !n)
                return false;
#else
            pollfd p{m_fd, POLLIN, 0};
            if (::poll(&p, 1, 0) <= 0)
                return true;
            const ssize_t n = ::recv(m_fd, buf, sizeof(buf), 0);
            if (n <= 0)
                return false;
#endif
            out.append(buf, static_cast<size_t>(n));
        }
    }

private:
#ifdef _WIN32
    void *m_h = nullptr;
#else
    int m_fd = -1;
#endif
};

inline std::string quoted(const std::string &s)
{
    std::string o = "\"";
    for (const char c : s)
    {
        if (c == '"' || c == '\\')
            o += '\\';
        if (static_cast<unsigned char>(c) >= 0x20)
            o += c;
    }
    return o + '"';
}

class Client
{
public:
    // Qualquer thread; barato (so guarda)
    void set(const Presence &p)
    {
        std::lock_guard<std::mutex> lk(m_m);
        m_want = p;
        if (!m_started)
        {
            m_started = true;
            std::thread([this] { run(); }).detach();
        }
    }

private:
    enum Op : uint32_t { Handshake, Frame, Close, Ping, Pong };

    bool send(uint32_t op, const std::string &json)
    {
        const uint32_t head[2] = {op, static_cast<uint32_t>(json.size())};
        return m_pipe.write(std::string(reinterpret_cast<const char *>(head), 8) + json);
    }
    // p nulo: tira o cartao
    bool activity(const Presence *p)
    {
#ifdef _WIN32
        const unsigned long pid = GetCurrentProcessId();
#else
        const long pid = ::getpid();
#endif
        std::string j = "{\"cmd\":\"SET_ACTIVITY\",\"nonce\":\"" + std::to_string(++m_nonce) + "\",\"args\":{\"pid\":" + std::to_string(pid);
        if (p)
        {
            j += ",\"activity\":{\"details\":" + quoted(p->details);
            if (!p->state.empty())
                j += ",\"state\":" + quoted(p->state);
            if (!p->large.empty())
            {
                j += ",\"assets\":{\"large_image\":" + quoted(p->large) + ",\"large_text\":" + quoted(p->largeText);
                if (!p->small.empty())
                    j += ",\"small_image\":" + quoted(p->small) + ",\"small_text\":" + quoted(p->smallText);
                j += "}";
            }
            j += ",\"timestamps\":{\"start\":" + std::to_string(p->start) + "}}";
        }
        return send(Frame, j + "}}");
    }
    // Trata os quadros inteiros que chegaram; false = conexao encerrada
    bool receive()
    {
        if (!m_pipe.read(m_in))
            return false;
        while (m_in.size() >= 8)
        {
            uint32_t head[2];
            std::memcpy(head, m_in.data(), 8);
            if (head[1] > (1u << 20))
                return false;
            if (m_in.size() < 8 + size_t(head[1]))
                break;
            const std::string body = m_in.substr(8, head[1]);
            m_in.erase(0, 8 + size_t(head[1]));
            if (head[0] == Close)
            {
                std::fprintf(stderr, "[discord] o Discord encerrou a conexao: %s\n", body.c_str());
                return false;
            }
            if (head[0] == Ping && !send(Pong, body))
                return false;
            if (head[0] == Frame && body.find("\"evt\":\"READY\"") != std::string::npos)
            {
                m_ready = true;
                std::fprintf(stderr, "[discord] conectado\n");
            }
            else if (head[0] == Frame && body.find("\"evt\":\"ERROR\"") != std::string::npos)
                std::fprintf(stderr, "[discord] recusado: %s\n", body.c_str());
        }
        return true;
    }
    void drop()
    {
        m_pipe.close();
        m_open = m_ready = m_shown = false;
        m_in.clear();
    }
    void run()
    {
        using clock = std::chrono::steady_clock;
        clock::time_point retry{}, next{}, answerBy{};
        Presence sent;
        for (;; std::this_thread::sleep_for(std::chrono::milliseconds(250)))
        {
            const auto now = clock::now();
            const bool on = settings::on(settings::Discord);
            if (!m_open)
            {
                if (!on || now < retry)
                    continue;
                retry = now + std::chrono::seconds(3);   // fechado, ou o pipe ocupado com outro programa
                if (!m_pipe.open())
                    continue;
                m_open = true;
                answerBy = now + std::chrono::seconds(60);   // com varias aberturas seguidas ele demora
                if (!send(Handshake, std::string("{\"v\":1,\"client_id\":\"") + kAppId + "\"}"))
                    drop();
                continue;
            }
            if (!receive() || (!m_ready && now > answerBy))   // caiu, ou nao respondeu a abertura
            {
                drop();
                continue;
            }
            if (!on)   // opcao desligada no painel: tira o cartao; o canal fica (o Discord demora a aceitar outro logo em seguida)
            {
                if (m_shown && !activity(nullptr))
                    drop();
                m_shown = false;
                continue;
            }
            Presence want;
            {
                std::lock_guard<std::mutex> lk(m_m);
                want = m_want;
            }
            if (!m_ready || now < next || (m_shown && want == sent))
                continue;
            if (!activity(&want))
            {
                drop();
                continue;
            }
            m_shown = true;
            sent = want;
            next = now + std::chrono::seconds(4);   // o Discord aceita 5 trocas a cada 20 s
            std::fprintf(stderr, "[discord] %s | %s | %s %s\n", want.details.c_str(), want.state.c_str(), want.large.c_str(), want.small.c_str());
        }
    }

    std::mutex m_m;
    Presence m_want;
    bool m_started = false;
    // so da thread do canal
    Pipe m_pipe;
    std::string m_in;
    uint64_t m_nonce = 0;
    bool m_open = false, m_ready = false, m_shown = false;
};

// Nunca destruido: a thread ainda roda enquanto o processo fecha (o Discord tira o cartao quando o canal cai)
inline Client &client()
{
    static Client *c = new Client;
    return *c;
}
} // namespace wotm::discord
