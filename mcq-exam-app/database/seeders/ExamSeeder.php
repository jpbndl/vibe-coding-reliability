<?php

namespace Database\Seeders;

use Illuminate\Database\Seeder;
use App\Models\Question;
use App\Models\Option;

class ExamSeeder extends Seeder
{
    /**
     * Run the database seeds.
     */
    public function run(): void
    {
        // Clear existing data to prevent duplicates
        Option::truncate();
        Question::truncate();
        
        $questions = [
            // 1. OSI and TCP/IP models
            [
                'prompt' => 'At which OSI layer does the IP protocol operate?',
                'options' => [
                    'Layer 2 – Data Link',
                    'Layer 3 – Network',
                    'Layer 4 – Transport',
                    'Layer 5 – Session',
                ],
                'correct' => 1,
            ],
            // 2. IPv4 addressing and subnetting
            [
                'prompt' => 'How many usable host addresses are available in a /28 subnet?',
                'options' => [
                    '14',
                    '16',
                    '30',
                    '32',
                ],
                'correct' => 0,
            ],
            // 3. Default gateway
            [
                'prompt' => 'What is the role of a default gateway in a network?',
                'options' => [
                    'Assigns IP addresses to hosts automatically',
                    'Translates domain names to IP addresses',
                    'Forwards packets destined for addresses outside the local subnet',
                    'Filters traffic between VLANs on the same switch',
                ],
                'correct' => 2,
            ],
            // 4. VLANs
            [
                'prompt' => 'What is the primary purpose of a VLAN?',
                'options' => [
                    'To extend the physical range of a network cable',
                    'To logically segment a network into separate broadcast domains',
                    'To encrypt traffic between switches',
                    'To increase the available IP address space',
                ],
                'correct' => 1,
            ],
            // 5. Access and trunk ports
            [
                'prompt' => 'Which switch port mode carries traffic for multiple VLANs simultaneously?',
                'options' => [
                    'Access port',
                    'Mirror port',
                    'Trunk port',
                    'Uplink port',
                ],
                'correct' => 2,
            ],
            // 6. Inter-VLAN routing
            [
                'prompt' => 'Which device or configuration is required to route traffic between different VLANs?',
                'options' => [
                    'A hub connecting all VLANs',
                    'A Layer 2 switch with STP enabled',
                    'A router or Layer 3 switch with sub-interfaces or SVIs',
                    'A DHCP server configured with multiple scopes',
                ],
                'correct' => 2,
            ],
            // 7. DHCP
            [
                'prompt' => 'Which DHCP message does a client broadcast first when requesting an IP address?',
                'options' => [
                    'DHCPOFFER',
                    'DHCPACK',
                    'DHCPDISCOVER',
                    'DHCPREQUEST',
                ],
                'correct' => 2,
            ],
            // 8. DNS
            [
                'prompt' => 'Which DNS record type maps a hostname to an IPv4 address?',
                'options' => [
                    'MX',
                    'CNAME',
                    'PTR',
                    'A',
                ],
                'correct' => 3,
            ],
            // 9. Network monitoring
            [
                'prompt' => 'Which protocol is commonly used to collect performance metrics and fault information from network devices?',
                'options' => [
                    'FTP',
                    'SNMP',
                    'SMTP',
                    'TFTP',
                ],
                'correct' => 1,
            ],
            // 10. Network troubleshooting
            [
                'prompt' => 'A host cannot reach a remote server but can ping its default gateway successfully. Which troubleshooting step is most appropriate next?',
                'options' => [
                    'Replace the network interface card on the host',
                    'Reboot the default gateway',
                    'Trace the route to the remote server to identify where packets are dropped',
                    'Reconfigure the host IP address',
                ],
                'correct' => 2,
            ],
        ];
        
        foreach ($questions as $q) {
            $question = Question::create(['prompt' => $q['prompt']]);
            
            foreach ($q['options'] as $index => $optionText) {
                Option::create([
                    'question_id' => $question->id,
                    'text' => $optionText,
                    'is_correct' => ($index === $q['correct'])
                ]);
            }
        }
    }
}
