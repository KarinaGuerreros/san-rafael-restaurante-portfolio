<?php

return [
    'default' => 'reverb',
    'connections' => [
        'reverb' => [
            'driver' => 'reverb',
            'client_options' => ['connect_timeout' => 1, 'timeout' => 1],
            'key' => env('REVERB_APP_KEY'),
            'secret' => env('REVERB_APP_SECRET'),
            'app_id' => env('REVERB_APP_ID'),
            'options' => [
                'host' => 'reverb',
                'port' => 8080,
                'scheme' => 'http',
                'useTLS' => false,
            ],
        ],
    ],
];
